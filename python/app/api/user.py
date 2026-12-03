from __future__ import annotations

from datetime import datetime, timedelta
from secrets import token_hex

from fastapi import APIRouter, Query

from ..db import exec_one, fetch_all, fetch_one, sql_binary, tx
from ..response import vo
from ..settings import settings
from ..utils import EMAIL_PATTERN, hash_password, password_matches, PASSWORD_PATTERN, encrypt_md5, mask_equip_id, new_token
from .common import token_verify_member

router = APIRouter(prefix="/api/user", tags=["user"])


@router.post("/login")
def login(username: str = Query(""), password: str = Query("")):
    with tx(write=True) as conn:
        user = fetch_one(conn, f"select * from users where {sql_binary('username')}=:username", {"username": username})
        if not user:
            return vo(-2)
        if not password_matches(password, user.get("password") or ""):
            return vo(-2)

        if not user["password"].startswith("scrypt$"):
            exec_one(conn, "update users set password=:pwd where ID=:uid",
                     {"pwd": hash_password(password), "uid": user["id"]})
        state = int(user.get("state") or 0)
        token_value: str | None = None
        if 0 < state < 4:
            token_value = new_token()
            out_time = datetime.now() + timedelta(hours=3)
            exec_one(conn, "delete from tokens where user_id=:uid", {"uid": user["id"]})
            exec_one(
                conn,
                "insert into tokens(user_id, token, out_time) values (:uid, :token, :out_time)",
                {"uid": user["id"], "token": token_value, "out_time": out_time},
            )
        return vo(state, token_value)


@router.post("/loginByEquip")
def login_by_equip(equip_id: str = Query("")):
    if settings.production:
        return vo(-2)
    with tx(write=True) as conn:
        equip_md5 = encrypt_md5(equip_id)
        equip = fetch_one(conn, "select * from equipment where equip_id=:equip_id", {"equip_id": equip_md5})
        if not equip:
            return vo(-2, "No Equipment")

        user = fetch_one(conn, "select * from users where ID=:uid", {"uid": equip["user_id"]})
        if not user:
            return vo(-2, "No Equipment")

        state = int(user.get("state") or 0)
        token_value: str | None = None
        if 0 < state < 4:
            token_value = new_token()
            out_time = datetime.now() + timedelta(hours=3)
            exec_one(conn, "delete from tokens where user_id=:uid", {"uid": user["id"]})
            exec_one(
                conn,
                "insert into tokens(user_id, token, out_time) values (:uid, :token, :out_time)",
                {"uid": user["id"], "token": token_value, "out_time": out_time},
            )
        return vo(state, token_value)


@router.post("/verify")
def verify(token: str = Query("")):
    with tx() as conn:
        status, user_view = token_verify_member(conn, token)
        return vo(status, user_view)


@router.post("/password")
def change_password(
    token: str = Query(""),
    origin_pass: str = Query(""),
    new_pass: str = Query(""),
):
    if len(new_pass) > 128 or not PASSWORD_PATTERN.fullmatch(new_pass):
        return vo(-2, "Password Invalid!")

    with tx(write=True) as conn:
        status, user_view = token_verify_member(conn, token)
        if status <= 0 or not user_view:
            return vo(status, "Token or Account Error.")

        new_md5 = hash_password(new_pass)
        correct = fetch_one(conn, "select password from users where ID=:uid", {"uid": user_view["id"]})
        if not correct or not password_matches(origin_pass, correct.get("password") or ""):
            return vo(1, "Origen Password Error.")

        rc = exec_one(conn, "update users set password=:pwd where ID=:uid", {"pwd": new_md5, "uid": user_view["id"]})
        if rc > 0:
            return vo(3, "Successful!")
        return vo(2, "Database Error!")


@router.post("/queryEquips")
def query_equips(token: str = Query(""), local: str = Query("")):
    with tx() as conn:
        status, user_view = token_verify_member(conn, token)
        if status <= 0 or not user_view:
            return vo(status)

        local_md5 = encrypt_md5(local)
        equips = fetch_all(conn, "select * from equipment where user_id=:uid", {"uid": user_view["id"]})

        no_add = False
        for equip in equips:
            if equip.get("equip_id") == local_md5:
                no_add = True
            equip["equip_id"] = mask_equip_id(equip.get("equip_id"))

        if len(equips) >= 5:
            no_add = True

        return vo(2 if no_add else 1, equips)


@router.post("/newEquipment")
def new_equipment(
    token: str = Query(""),
    equip_id: str = Query(""),
    name: str = Query(""),
    password: str = Query(""),
):
    if settings.production:
        return vo(-2)
    with tx(write=True) as conn:
        status, user_view = token_verify_member(conn, token)
        if status <= 0 or not user_view:
            return vo(-2, "Login Error")

        user = fetch_one(conn, "select * from users where ID=:uid", {"uid": user_view["id"]})
        if not user:
            return vo(-2, "Login Error")

        if not password_matches(password, user.get("password") or ""):
            return vo(-2, "Login Error")

        equip_md5 = encrypt_md5(equip_id)
        exists = fetch_one(conn, "select * from equipment where equip_id=:equip_id", {"equip_id": equip_md5})
        if exists:
            return vo(-1, "Equipment Registeded")

        count = fetch_one(conn, "select count(*) as c from equipment where user_id=:uid", {"uid": user_view["id"]})
        if count and int(count["c"]) >= 5:
            return vo(0, "Full Equipment")

        exec_one(
            conn,
            "insert into equipment(name, equip_id, user_id) values (:name, :equip_id, :uid)",
            {"name": name, "equip_id": equip_md5, "uid": user_view["id"]},
        )
        return vo(1, "Successful!")


@router.post("/deleteEquipment")
def delete_equipment(token: str = Query(""), id: int = Query(...)):
    with tx() as conn:
        status, user_view = token_verify_member(conn, token)
        if status <= 0 or not user_view:
            return vo(-2, "Login Error")

        equip = fetch_one(conn, "select * from equipment where id=:id", {"id": id})
        if not equip:
            return vo(-1, "Not Record")

        if int(equip.get("user_id") or 0) != int(user_view["id"]):
            return vo(0, "Not Belong")

        exec_one(conn, "delete from equipment where id=:id", {"id": id})
        return vo(1, "Successful!")


@router.post("/contact")
def contact(
    token: str = Query(""),
    origin_pass: str = Query(""),
    email: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
):
    with tx() as conn:
        status, user_view = token_verify_member(conn, token)
        if status <= 0 or not user_view:
            return vo(status, "Token or Account Error.")

        correct = fetch_one(conn, "select password from users where ID=:uid", {"uid": user_view["id"]})
        if not correct or not password_matches(origin_pass, correct.get("password") or ""):
            return vo(1, "Origen Password Error.")

        rc = exec_one(
            conn,
            "update users set phone=:phone, email=:email, wechat_id=:wechat_id where ID=:uid",
            {"phone": phone, "email": email, "wechat_id": wechat_id, "uid": user_view["id"]},
        )
        if rc > 0:
            return vo(3, "Successful!")
        return vo(2, "Database Error!")


@router.post("/logout")
def logout(token: str = Query("")):
    # Java returns int
    with tx(write=True) as conn:
        exists = fetch_one(conn, "select count(*) as c from tokens where tokens.token=:token", {"token": token})
        if not exists or int(exists["c"]) == 0:
            return -1
        exec_one(conn, "delete from tokens where token=:token", {"token": token})
        return 0


@router.post("/register")
def register(
    username: str = Query(""),
    password: str = Query(""),
    name: str = Query(""),
    card_id: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
    student_id: str = Query(""),
    email: str = Query(""),
):
    if (not username.strip() or len(username) > 30 or not name.strip() or len(name) > 40
            or not EMAIL_PATTERN.fullmatch(email) or len(email) > 100 or len(phone) > 20
            or len(password) > 128 or not PASSWORD_PATTERN.fullmatch(password)):
        return vo(-1, "Invalid Registration")

    with tx(write=True) as conn:
        exists = fetch_one(conn, "select * from users where username=:username", {"username": username})
        if exists:
            return vo(-1, "The currently registered username already exists, please change it and try again\n")

        pwd_md5 = hash_password(password)
        exec_one(
            conn,
            "insert into users(username, password, name, card_id, phone, state, wechat_id, student_id, email)"
            " values (:username, :password, :name, :card_id, :phone, :state, :wechat_id, :student_id, :email)",
            {
                "username": username,
                "password": pwd_md5,
                "name": name,
                "card_id": card_id,
                "phone": phone,
                "state": -1,
                "wechat_id": wechat_id,
                "student_id": student_id or token_hex(5).upper(),
                "email": email,
            },
        )
        return vo(0, "Your account has been registered. Please wait for the review to be passed before use.")
