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
        redirect: '/main/inbox'},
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

router.beforeEach(async (to, from, next) => {
  NProgress.start();
  if(to.name !== '404') {
    if(to.name !== 'Login' && Cookies.get('admin_token') === undefined) {
      if(from.name !== 'Login' && from.path !== '/'){
        layer.msg( "请重新登录");
      }
      next('/login');
    }
    if(Cookies.get('admin_token') !== undefined){
      try{
        const response = await Service.post('/user/verify?token=' + Cookies.get('admin_token'));
        if(response.status !== 200){
          layer.msg("账号状态已变更，请重新登录");
          Cookies.remove('admin_token');
          next('/login');
        }
        if(response.data.status <= 0){
          layer.msg("账号状态已变更，请重新登录");
          Cookies.remove('admin_token');
          next('/login');
        }
        if(to.name === 'Login' && response.data.status > 0)
          next('/main');
      }
      catch (error) {
        layer.msg("网络错误", {icon: 2});
        Cookies.remove('admin_token');
        next('/login');
      }
    }
  }
  if (to.meta && to.meta.title) {
    document.title = to.meta.title;
  }
  next();
});

router.afterEach(() => {
  NProgress.done();
});

router.Axios = Service;
export default router
