import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import store from './store'
import LayUI, {layer} from '@layui/layui-vue'
import '@layui/layui-vue/lib/index.css'
import './club.css'
import Cookies from 'js-cookie'

const app = createApp(App)
    .use(store)
    .use(router)
    .use(LayUI)
    .use(Cookies)
    .component('layer', layer);

// Set via public/config.js — points to the client (member) frontend URL
app.config.globalProperties.$findUrl = process.env.VUE_APP_MEMBER_URL || window.location.origin;
app.config.globalProperties.$http = router.Axios;
app.config.globalProperties.$clear = function (){
    if(Cookies.get('admin_token') !== undefined){
        Cookies.remove('admin_token');
        layer.msg("账号状态已变更，请重新登录");
    }else{
        layer.msg("请重新登录");
    }
    this.$router.push('/login');
}

app.config.errorHandler = function (err, vm, info) {
    // 输出错误和提供更多信息
    console.error(`捕获到错误：${err.toString()}\n信息：${info}`);
};

app.mount('#app');
