import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/Home.vue'
import Cookies from 'js-cookie'
import Axios from "axios"
import {layer} from "@layui/layui-vue";
import NProgress from 'nprogress'
import 'nprogress/nprogress.css'

const Service = Axios.create({
  baseURL: "/admin/api",
  timeout: 8000
});

// Move legacy API parameters into the POST body before the browser sends them.
Service.interceptors.request.use(config => {
    if (config.method === 'post' && config.url.includes('?')) {
        const index = config.url.indexOf('?');
        config.data = new URLSearchParams(config.url.slice(index + 1).replace(/\s*\n\s*/g, ''));
        config.url = config.url.slice(0, index);
    }
    return config;
});



const routes = [
  { path: '',
    redirect: '/login'},
  {
    path: '/main',
    name: 'home',
    component: HomeView,
    meta:{title: "常网俱乐部后台"},
    children:[
      { path: '',
        redirect: '/main/club'},
      {
        path: '/main/club',
        component: () => import('@/views/ClubOperations.vue'),
        meta: {title: '常网俱乐部后台 · 俱乐部维护'},
      },
      {
        path: '/main/inbox',
        component: () => import('@/views/Inbox.vue'),
        meta: {title: '常网俱乐部后台 · 首页'},
      },
      {
        path: '/main/user/',
        component: () => import('@/views/UserList.vue'),
        meta: {title: '常网俱乐部后台 · 会员管理', keepAlive: false},
      },
      {
        path: '/main/user/approve',
        component: () => import('@/views/UserReviewList.vue'),
        meta: {title: '常网俱乐部后台 · 会员审核'},
      },
      {
        path: '/main/user/credit',
        component: () => import('@/views/UserUnsignedList.vue'),
        meta: {title: '常网俱乐部后台 · 缺席管理'},
      },
      {
        path: '/main/action/create',
        component: () => import('@/views/ActionCreate.vue'),
        meta: {title: '常网俱乐部后台 · 创建球局'},
      },
      {
        path: '/main/action',
        component: () => import('@/views/ActionList.vue'),
        meta: {title: '常网俱乐部后台 · 球局管理'},
      },
      {
        path: '/main/records',
        component: () => import('@/views/RecordsList.vue'),
        meta: {title: '常网俱乐部后台 · 出场记录'},
      },
      {
        path: '/main/records/worker',
        component: () => import('@/views/WorkRecordsList.vue'),
        meta: {title: '常网俱乐部后台 · 组织记录'},
      }
    ]
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta:{title: "常网俱乐部后台 · 登录"}
  },
  {
    path: '/:catchAll(.*)',
    name: '404',
    meta: {title: '页面找不到'},
    component: () => import('../views/404.vue')
  }
]

const router = createRouter({
  history: createWebHistory(process.env.BASE_URL),
  routes
})

router.beforeEach(async (to) => {
  NProgress.start();
  if (to.meta?.title) document.title = to.meta.title;
  if (to.name === '404') return;
  const token = Cookies.get('admin_token');
  if (!token) return to.name === 'Login' ? undefined : '/login';
  try {
    const { data } = await Service.post('/user/verify?token=' + token);
    if (data.status > 0) return to.name === 'Login' ? '/main' : undefined;
    layer.msg('账号状态已变更，请重新登录');
  } catch {
    layer.msg('暂时无法验证管理员会话');
  }
  Cookies.remove('admin_token');
  if (to.name !== 'Login') return '/login';
});

router.afterEach(() => {
  NProgress.done();
});

router.Axios = Service;
export default router
