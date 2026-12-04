import Cookies from 'js-cookie';
import court from '@/assets/club-court.webp';
import { when } from '@/clubApi';

export const inWeChat = /MicroMessenger/i.test(navigator.userAgent);
const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent);
const initialUrl = location.href.split('#')[0];
const imgUrl = new URL(court, location.origin).href;
const methods = ['updateAppMessageShareData', 'updateTimelineShareData'];
const clock = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const date = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', month: 'numeric', day: 'numeric',
});

let sdk;
let verifiedUrl;
let sharedEvent = false;
let generation = 0;
let queue = Promise.resolve();

export function eventShareData(event, link, image = imgUrl) {
  const start = new Date(event.open_time);
  const end = new Date(event.close_time);
  const range = !event.open_time || !event.close_time || isNaN(start) || isNaN(end)
    ? when(event.open_time)
    : date.format(start) === date.format(end)
      ? `${date.format(start)} ${clock.format(start)}–${clock.format(end)}`
      : `${date.format(start)} ${clock.format(start)}–${date.format(end)} ${clock.format(end)}`;
  const level = event.level_min == null || event.level_max == null ? '不限水平' :
    `水平 ${event.level_min.toFixed(1)}–${event.level_max.toFixed(1)}`;
  return { title: event.title, desc: [range, event.venue_name, event.format, level].filter(Boolean).join('｜'),
    link, imgUrl: image };
}

function loadSdk(host) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    const fail = () => {
      clearTimeout(timer);
      script.remove();
      reject(new Error('WeChat SDK unavailable'));
    };
    const timer = setTimeout(fail, 5000);
    script.src = `https://${host}/open/js/jweixin-1.6.0.js`;
    script.onload = () => {
      clearTimeout(timer);
      if (window.wx) resolve(window.wx);
      else fail();
    };
    script.onerror = fail;
    document.head.append(script);
  });
}

async function sign(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch('/api/wechat/js-sdk', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Club-Token': Cookies.get('token') || '' },
      body: JSON.stringify({ url }),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error('WeChat signature unavailable');
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

function configure(wx, config) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(fail, 5500);
    function fail() {
      clearTimeout(timer);
      reject(new Error('WeChat configuration unavailable'));
    }
    wx.error(fail);
    wx.config({ appId: config.appId, nonceStr: config.nonceStr, timestamp: config.timestamp,
      signature: config.signature, jsApiList: methods });
    wx.ready(() => {
      clearTimeout(timer);
      resolve();
    });
  });
}

function update(wx, method, data) {
  return new Promise(resolve => {
    const timer = setTimeout(() => resolve(false), 3500);
    const finish = ready => { clearTimeout(timer); resolve(ready); };
    if (typeof wx[method] !== 'function') return finish(false);
    wx[method]({ ...data, success: () => finish(true), fail: () => finish(false) });
  });
}

export function setWeChatEventShare(data) {
  if (!inWeChat) return Promise.resolve(false);
  const current = ++generation;
  const address = ios ? initialUrl : location.href.split('#')[0];
  const neutral = { title: '常网俱乐部', desc: '', link: new URL('/', location.origin).href, imgUrl };
  queue = queue.then(async () => {
    if (!data) {
      if (!sharedEvent) return false;
      const [friends, timeline] = await Promise.all(methods.map(method => update(sdk, method, neutral)));
      sharedEvent = !(friends && timeline);
      return false;
    }
    if (generation !== current) return false;
    if (verifiedUrl !== address) {
      const config = await sign(address);
      if (!config.enabled || generation !== current) return false;
      sdk ||= await loadSdk('res.wx.qq.com').catch(() => loadSdk('res2.wx.qq.com'));
      if (generation !== current) return false;
      // Refresh the Android signature when the visible history URL changes.
      await configure(sdk, config);
      verifiedUrl = address;
    }
    if (!verifiedUrl || generation !== current) return false;
    const { desc, ...rest } = data;
    const [friends, timeline] = await Promise.all([
      update(sdk, methods[0], { ...rest, desc }), update(sdk, methods[1], rest),
    ]);
    sharedEvent ||= friends || timeline;
    if (!friends) verifiedUrl = undefined;
    return generation === current && friends;
  }).catch(() => false);
  return queue;
}
