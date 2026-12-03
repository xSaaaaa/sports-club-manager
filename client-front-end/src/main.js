import { createApp } from 'vue'
import Vant, {showFailToast} from 'vant'
import App from './App.vue'
import router from './router'
import store from './store'
import VueQrcode from 'vue-qrcode'
import QrReader from 'vue3-qr-reader'
import Cookies from 'js-cookie'
import axios from 'axios'

import 'vant/lib/index.css'
import '@/assets/global.css'


axios.defaults.timeout = 8000
// axios.defaults.baseURL = 'https://api.your-club.com/api'
// axios.defaults.baseURL = 'http://localhost:8081/api'
axios.defaults.baseURL = "/api"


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
    .use(Cookies)
    .use(QrReader)
    .component('vue-qrcode', VueQrcode)

app.config.globalProperties.$http = axios

app.config.globalProperties.$memberVerify = function (){
    const token = Cookies.get('token');
    if(token == null)
    this.$router.push('/inbox');
    else
        this.$http.post('/user/verify?token=' + Cookies.get('token'))
                  .then(response =>{
                      if(response.status !== 200){
                          Cookies.remove('token');
                          this.$router.push('/inbox');
                      }
                      else if(response.data.status <= 0){
                          showFailToast("账号状态已变更，请重新登录。\n");
                          Cookies.remove('token');
                          this.$router.push('/inbox');
                      }
                      else if(response.data.status > 3){
                          Cookies.remove('token');
                          this.$router.push('/inbox');
                      }
                      else if(response.data.data.state === 3)
                          this.$router.push('/staff');
                  }).
                  catch(error =>{
                      Cookies.remove('token');
                      this.$router.push('/inbox');
                  });
}

app.config.globalProperties.$staffVerify = function (){
    const token = Cookies.get("token");
    if(token == null)
        this.$router.push('/inbox');
    else
        this.$http.post('/user/verify?token=' + Cookies.get('token'))
            .then(response =>{
                if(response.status !== 200){
                    Cookies.remove('token');
                    this.$router.push('/inbox');
                }
                else if(response.data.status <= 0){
                    showFailToast("账号状态已变更，请重新登录。\n");
                    Cookies.remove('token');
                    this.$router.push('/inbox');
                }
                else if(response.data.data.state > 0 && response.data.data.state < 3)
                    this.$router.push('/main');
            }).
        catch(error =>{
            Cookies.remove('token');
            this.$router.push('/inbox');
        });
}

app.mount('#app')
