import re, time, requests
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
pats={'widget_js':r'envision-assistant-widget[^"\' ]*','t2x_assistant':r't2x-assistant[^"\' ]*','ask_ai':r'Ask AI','assist_endpoint':r'data-assistant-endpoint="[^"]*"','t2x_widget':r't2x[_-]widget[a-z_-]*','helper_panel':r'Help from [^<"]{0,40}','mic':r'Speak'}
def get(u):
    r=requests.get(u,headers={'User-Agent':UA},timeout=30,allow_redirects=True)
    print('GET',u,r.status_code,len(r.text),'final',r.url, 'cache',r.headers.get('x-litespeed-cache') or r.headers.get('x-cache'), 'pp',r.headers.get('permissions-policy','')[:80])
    for k,p in pats.items():
        m=sorted(set(re.findall(p,r.text)))
        print(' ',k,len(m),m[:3])
    return r
r=get('https://envision-connect.com/')
prod=re.findall(r'href="(https://envision-connect\.com/product/[^"#?]+)"',r.text)
time.sleep(5)
if prod: get(prod[0])
else: print('no product link on home')
