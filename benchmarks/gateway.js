// Real-provider load test. Run only against an authorized deployment.
// k6 run -e MODELAXIS_API_KEY=... -e MODEL=ollama/qwen2.5:0.5b benchmarks/gateway.js
import http from 'k6/http';
import {check,sleep} from 'k6';
export const options={vus:2,duration:'20s',thresholds:{http_req_failed:['rate<0.05']}};
export default function(){
 const r=http.post(`${__ENV.BASE_URL||'http://localhost:8000'}/v1/chat/completions`,JSON.stringify({model:__ENV.MODEL||'ollama/qwen2.5:0.5b',messages:[{role:'user',content:'Reply with one word: ready.'}],max_tokens:8}),{headers:{Authorization:`Bearer ${__ENV.MODELAXIS_API_KEY}`,'Content-Type':'application/json'}});
 check(r,{'completion returned':r=>r.status===200});sleep(1);
}
