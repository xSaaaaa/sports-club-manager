import { createApp } from 'vue'
import Vant, {showFailToast} from 'vant'
import App from './App.vue'
import router from './router'
import store from './store'
import VueQrcode from 'vue-qrcode'
import QrReader from 'vue3-qr-reader'
import axios from 'axios'

import 'vant/lib/index.css'
import '@/assets/global.css'


axios.defaults.timeout = 8000
// axios.defaults.baseURL = 'https://api.your-club.com/api'
// axios.defaults.baseURL = 'http://localhost:8081/api'
axios.defaults.baseURL = "/api"
axios.defaults.headers.common['X-Club-Request'] = '1'


// Move legacy API parameters into the POST body before the browser sends them.
axios.interceptors.request.use(config => {
    if (config.method === 'post' && config.url.includes('?')) {
        const index = config.url.indexOf('?');
        config.data = new URLSearchParams(config.url.slice(index + 1).replace(/\s*\n\s*/g, ''));
        config.url = config.url.slice(0, index);
    }
    return config;
});




const app = createApp(App)
    .use(store)
    .use(router)
    .use(Vant)
    .use(QrReader)
    .component('vue-qrcode', VueQrcode)

app.config.globalProperties.$http = axios

app.config.globalProperties.$memberVerify = async function () {
    try {
        const { data } = await axios.post('/user/verify');
        if (data.status <= 0) await this.$router.push('/login');
    } catch {
        showFailToast('暂时无法验证登录状态');
    }
}

app.config.globalProperties.$staffVerify = async function () {
    try {
        const { data } = await axios.post('/user/verify');
        if (data.status <= 0) await this.$router.push('/login');
        else if (data.data.state !== 3) await this.$router.push('/main');
    } catch {
        showFailToast('暂时无法验证登录状态');
    }
}

app.mount('#app')
