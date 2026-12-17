export class ModelAxis {
  constructor(private key: string, private baseURL = 'http://localhost:8000/v1') {}
  async complete(model: string, messages: {role:'user'|'assistant'|'system';content:string}[], signal?: AbortSignal) {
    const response = await fetch(`${this.baseURL}/chat/completions`, {method:'POST',signal,headers:{Authorization:`Bearer ${this.key}`,'Content-Type':'application/json'},body:JSON.stringify({model,messages})});
    if (!response.ok) throw new Error(`ModelAxis request failed (${response.status}): ${await response.text()}`);
    return response.json();
  }
}
