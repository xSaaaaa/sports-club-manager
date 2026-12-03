from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from ..club import ClubToken, administrator, audit, member
from ..db import exec_one, fetch_all, fetch_one, tx
from ..schedule import club_now

router = APIRouter(prefix="/api/club/venues", tags=["场馆"])
admin_router = APIRouter(prefix="/admin/api/club", tags=["场馆维护"])
Text = Annotated[str, StringConstraints(min_length=1, max_length=120)]
Clock = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
Verification = Literal["unverified", "verified"]


class CatalogData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VerifiedData(CatalogData):
    source: str = Field(default="", max_length=300)
    verified_on: date | None = None
    verification: Verification = "unverified"

    @model_validator(mode="after")
    def verify_source(self):
        if self.verification == "verified" and (
            not self.source or not self.verified_on or self.verified_on > club_now().date()
        ):
            raise ValueError("已核实资料需要来源及有效核实日期")
        return self


def valid_photo(value):
    if value and not (value.startswith("/") and not value.startswith("//")
                      or (urlsplit(value).scheme == "https" and urlsplit(value).hostname)):
        raise ValueError("图片须使用站内路径或 HTTPS 链接")
    return value


class Venue(VerifiedData):
    name: Text
    district: Text
    address: Text
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    contact: str = Field(default="", max_length=80)
    hours: str = Field(default="", max_length=250)
    parking: str = Field(default="", max_length=250)
    photo: str = Field(default="", max_length=300)
    active: bool = True

    _photo = field_validator("photo")(valid_photo)

    @model_validator(mode="after")
    def coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("经纬度须成对填写")
        return self


class Court(CatalogData):
    venue_id: int = Field(gt=0)
    name: Text
    indoor: bool
    surface: Text
    court_count: int = Field(ge=1, le=300)
    photo: str = Field(default="", max_length=300)
    active: bool = True

    _photo = field_validator("photo")(valid_photo)


class Price(VerifiedData):
    court_type_id: int = Field(gt=0)
    weekday: int = Field(ge=1, le=7)
    start_time: Clock
    end_time: Clock | Literal["24:00"]
    holiday: bool = False
    amount: int = Field(ge=0, le=1000000)
    lighting: int = Field(default=0, ge=0, le=1000000)
    conditions: str = Field(default="", max_length=250)
    active: bool = True

    @model_validator(mode="after")
    def spans(self):
        if self.start_time >= self.end_time:
            raise ValueError("结束时刻须晚于开始时刻")
        return self


def freshness(row, days):
    if row["verification"] != "verified" or not row["verified_on"]:
        return "unverified"
    return "stale" if (club_now().date() - date.fromisoformat(row["verified_on"])).days > days else "verified"


def catalog(conn, *, admin=False, venue_id=None):
    params = {"venue": venue_id}
    rules = fetch_one(conn, "SELECT price_stale_days FROM club_rules WHERE id=1")
    days = rules["price_stale_days"]
    venues = fetch_all(conn, "SELECT * FROM venues WHERE (:venue IS NULL OR id=:venue)"
                       + ("" if admin else " AND active=1") + " ORDER BY district,name,id", params)
    courts = fetch_all(conn, "SELECT * FROM court_types WHERE (:venue IS NULL OR venue_id=:venue)"
                       + ("" if admin else " AND active=1") + " ORDER BY id", params)
    prices = fetch_all(conn, """
        SELECT p.* FROM venue_prices p JOIN court_types c ON c.id=p.court_type_id
        WHERE (:venue IS NULL OR c.venue_id=:venue)
    """ + ("" if admin else " AND p.active=1") + " ORDER BY holiday,weekday,start_time,id", params)
    price_groups = {}
    for row in prices:
        row["freshness"] = freshness(row, days)
        if not admin and row["freshness"] == "unverified":
            row["amount"] = None
            row["lighting"] = None
        price_groups.setdefault(row["court_type_id"], []).append(row)
    court_groups = {}
    for row in courts:
        row["prices"] = price_groups.get(row["id"], [])
        court_groups.setdefault(row["venue_id"], []).append(row)
    for row in venues:
        row["freshness"] = freshness(row, days)
        row["courts"] = court_groups.get(row["id"], [])
    return venues


@router.get("")
def list_venues(token: ClubToken, district: str = Query("", max_length=120), indoor: bool | None = None,
                surface: str = Query("", max_length=120), court_type: str = Query("", max_length=120),
                min_price: int | None = Query(None, ge=0), max_price: int | None = Query(None, ge=0),
                offset: int = Query(0, ge=0)):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "最低价格不能高于最高价格")
    with tx() as conn:
        member(conn, token)
        result = []
        for row in catalog(conn):
            if district and row["district"] != district:
                continue
            courts = [c for c in row["courts"] if (indoor is None or bool(c["indoor"]) == indoor)
                      and (not surface or c["surface"] == surface) and (not court_type or c["name"] == court_type)]
            if not courts and (indoor is not None or surface or court_type):
                continue
            prices = [p["amount"] for c in courts for p in c["prices"]
                      if not p["holiday"] and p["amount"] is not None
                      and (min_price is None or p["amount"] >= min_price)
                      and (max_price is None or p["amount"] <= max_price)]
            if (min_price is not None or max_price is not None) and not prices:
                continue
            result.append({**row, "courts": courts, "price_low": min(prices, default=None),
                           "price_high": max(prices, default=None)})
        return {"items": result[offset:offset+50], "more": len(result) > offset + 50}


@router.get("/{venue_id}")
def get_venue(venue_id: int, token: ClubToken):
    with tx() as conn:
        member(conn, token)
        rows = catalog(conn, venue_id=venue_id)
        if not rows:
            raise HTTPException(404, "场馆不存在或已下架")
        return rows[0]


@admin_router.get("/venues")
def admin_venues(token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        return {"items": catalog(conn, admin=True)}


def write_catalog(conn, admin, table, data, item_id):
    values = data.model_dump(mode="json")
    prior = None
    if item_id is not None:
        prior = fetch_one(conn, f"SELECT * FROM {table} WHERE id=:id", {"id": item_id})
        if not prior:
            raise HTTPException(404, "记录不存在")
        if prior == {"id": item_id, **values}:
            return {"id": item_id}
        setters = ",".join(f"{key}=:{key}" for key in values)
        exec_one(conn, f"UPDATE {table} SET {setters} WHERE id=:id", {**values, "id": item_id})
    else:
        columns = ",".join(values)
        bound = ",".join(f":{key}" for key in values)
        exec_one(conn, f"INSERT INTO {table}({columns}) VALUES ({bound})", values)
        item_id = fetch_one(conn, "SELECT last_insert_rowid() AS id")["id"]
    audit(conn, admin["id"], table + ".saved", item_id, {"from": prior, "to": values})
    return {"id": item_id}


@admin_router.post("/venues")
def save_venue(data: Venue, token: ClubToken, item_id: int | None = Query(None, gt=0)):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        return write_catalog(conn, admin, "venues", data, item_id)


@admin_router.post("/courts")
def save_court(data: Court, token: ClubToken, item_id: int | None = Query(None, gt=0)):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        if not fetch_one(conn, "SELECT 1 FROM venues WHERE id=:id", {"id": data.venue_id}):
            raise HTTPException(404, "场馆不存在")
        if item_id and fetch_one(conn, "SELECT 1 FROM court_types WHERE id=:id AND venue_id<>:venue",
                                 {"id": item_id, "venue": data.venue_id}):
            raise HTTPException(409, "已有场地类型不能迁移到其他场馆")
        return write_catalog(conn, admin, "court_types", data, item_id)


@admin_router.post("/prices")
def save_price(data: Price, token: ClubToken, item_id: int | None = Query(None, gt=0)):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        values = {**data.model_dump(), "id": item_id or 0}
        if not fetch_one(conn, "SELECT 1 FROM court_types WHERE id=:court_type_id", values):
            raise HTTPException(404, "场地类型不存在")
        if item_id and fetch_one(conn, "SELECT 1 FROM venue_prices WHERE id=:id AND court_type_id<>:court_type_id", values):
            raise HTTPException(409, "已有价格规则不能迁移到其他场地")
        if data.active and fetch_one(conn, """
            SELECT 1 FROM venue_prices WHERE active=1 AND id<>:id AND court_type_id=:court_type_id
            AND weekday=:weekday AND holiday=:holiday AND start_time<:end_time AND :start_time<end_time
        """, values):
            raise HTTPException(409, "相同日期类型及星期的价格时段存在重叠")
        return write_catalog(conn, admin, "venue_prices", data, item_id)


@admin_router.get("/venues/history/{kind}/{item_id}")
def venue_history(kind: Literal["venues", "court_types", "venue_prices"], item_id: int, token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        return {"items": fetch_all(conn, """
            SELECT * FROM club_audit WHERE kind=:kind AND target_id=:id ORDER BY id DESC LIMIT 100
        """, {"kind": kind + ".saved", "id": item_id})}
