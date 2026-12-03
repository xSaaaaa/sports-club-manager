import { createRouter, createWebHistory } from 'vue-router';
import Cookies from "js-cookie";
import ClubHome from '@/views/MemberViews/ClubHome.vue';
import { clubApi, eventReturn } from '@/clubApi';
import RegisterView from '@/views/RegisterView.vue';
import LoginView from "@/views/LoginView.vue";
import LoginInbox from "@/views/LoginInbox.vue";
import StaffHomeView from '@/views/StaffViews/StaffHomeView.vue';

const routes = [
  { path: "/wechat", component: () => import("@/views/WechatView.vue"), meta: { title: "微信登录 · 常网俱乐部" } },
  { path: '/privacy', component: () => import('@/views/PrivacyView.vue'), meta: { title: '隐私说明 · 常网俱乐部' } },
  {
    path: '/',
    redirect: '/inbox',
  },
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: {title: '账号密码登录 · 常网俱乐部'}
  },
  {
    path: '/inbox',
    name: 'inbox',
    component: LoginInbox,
    meta: {title: '常网俱乐部'}
  },
  {
    path: '/register',
    name: 'register',
    component: RegisterView,
    meta: {title: '注册会员 · 常网俱乐部'}
  },
  {
    path: '/findAccount',
    name: 'findAccount',
    component: () => import('../views/FindAccount.vue'),
    meta: {title: '找回账号'}
  },
  {
    path: '/adminFindAccount',
    name: 'adminFindAccount',
    component: () => import('../views/FindAccount.vue'),
    meta: {title: 'Club Portal - Account Query'}
  },
  {
    path: '/resetPassword',
    name: 'resetPassword',
    component: () => import('../views/ResetPassword.vue'),
    meta: {title: '重置密码'}
  },
  {
    path: '/adminResetPassword',
    name: 'adminResetPassword',
    component: () => import('../views/ResetPassword.vue'),
    meta: {title: 'Club Portal - Password Reset'}
  }
  ,{
    path: '/main',
    name: 'MemberHomeView',
    component: ClubHome,
    meta: {title: '常网俱乐部', club: true, active: true},
    children: [
      { path: '', redirect: '/main/events' },
      { path: 'events', component: () => import('@/views/MemberViews/ClubEvents.vue') },
      { path: 'events/:id(\\d+)', component: () => import('@/views/MemberViews/ClubEventDetail.vue') },
      { path: 'events/:id(\\d+)/edit', component: () => import('@/views/MemberViews/ClubEventForm.vue') },
      { path: 'venues', component: () => import('@/views/MemberViews/ClubVenues.vue') },
      { path: 'venues/:id(\\d+)', component: () => import('@/views/MemberViews/ClubVenues.vue') },
      { path: 'create', component: () => import('@/views/MemberViews/ClubEventForm.vue') },
      { path: 'mine', component: () => import('@/views/MemberViews/ClubMine.vue'), meta: { active: false } },
      { path: 'mine/profile', component: () => import('@/views/MemberViews/ClubMine.vue') },
      { path: 'notifications', component: () => import('@/views/MemberViews/ClubNotifications.vue'), meta: { active: false } },
      { path: 'membership',
        name: 'member_membership',
        component: () => import('../views/MemberViews/InboxView.vue')},
      { path: 'action',
        component: () => import('../views/MemberViews/ActionView.vue')},
      { path: 'records',
        component: () => import('../views/MemberViews/RecordsView.vue')},
      { path: 'others',
        component: () => import('../views/MemberViews/OthersView.vue'),
      }
    ]
  },{
    path:'/staff',
    name: 'StaffHomeView',
    component: StaffHomeView,
    meta: {title: 'Stuff Duty System'},
    children: [
      { path: 'membership',
        name: 'staff_membership',
        component: () => import('../views/MemberViews/InboxView.vue')},
      { path: 'work',
        component: () => import('../views/StaffViews/StaffWorkView.vue')},
      { path: '',
        redirect: '/staff/work'}
    ]
  },
  {
    path: '/staff/scan',
    name: 'StaffScanView',
    component: () => import('../views/StaffViews/StaffScanView.vue'),
    meta: {title: '审核'}
  },
  {
    path: '/:catchAll(.*)',
    meta: {title: '页面找不到'},
    component: () => import('../views/404.vue')
  }
]

const router = createRouter({
  history: createWebHistory(process.env.BASE_URL),
  routes
})

router.beforeEach(async (to) => {
  if (to.meta && to.meta.title) {
    document.title = to.meta.title; // 设置页面标题
  }
  if (!to.meta.club) return;
  const next = eventReturn(to.path) || undefined;
  if (!Cookies.get('token')) return { name: 'login', query: { next } };
  try {
    const user = await clubApi('/me');
    if (to.meta.active && user.membership !== 'active') return { path: '/main/mine', query: { next } };
  } catch (failure) {
    if (failure.status === 401) {
      Cookies.remove('token');
      return { name: 'login', query: { next } };
    }
    if (to.path !== '/main/mine') return '/main/mine';
  }
});
export default router
