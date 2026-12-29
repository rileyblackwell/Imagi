import { chromium, webkit } from 'playwright'
import fs from 'node:fs'
import { execSync } from 'node:child_process'
const out=process.env.OUT, base='http://localhost:5173', app='http://localhost:5199'
const auth=JSON.parse(fs.readFileSync('/tmp/token.json','utf8')), slug=fs.readFileSync('/tmp/slug','utf8').trim(), pid=fs.readFileSync('/tmp/pid','utf8').trim()
fs.mkdirSync(out,{recursive:true})
const db=(reset)=>{ fs.writeFileSync('/tmp/q.py',`
from apps.Imagi.Build.models import *
${reset?`AppError.objects.filter(project_id=${pid}).delete()
AgentMessage.objects.filter(conversation__project_id=${pid},content__startswith='[App error]').delete()
AgentConversation.objects.filter(project_id=${pid}).update(queued_prompt='',run_started_at=None)
`:''}
import json
print('DB'+json.dumps({'errors':list(AppError.objects.filter(project_id=${pid}).values_list('status','text')),'asked_ai':AgentMessage.objects.filter(conversation__project_id=${pid},content__startswith='[App error]').count(),'running':AgentConversation.objects.filter(project_id=${pid},run_started_at__isnull=False).count(),'staged':AgentConversation.objects.filter(project_id=${pid}).exclude(queued_prompt='').count()}))
`); return JSON.parse(execSync('pipenv run python manage.py shell < /tmp/q.py 2>/dev/null',{cwd:process.env.DJ}).toString().split('\n').find(l=>l.includes('DB{')).replace(/^.*DB/,'')) }
// The app itself: a small page with a bridge, which logs one error when it opens.
const page=`<!doctype html><meta name=viewport content="width=device-width"><body style="margin:0;font:16px sans-serif;background:#1d1a17;color:#fff"><div style="padding:48px 24px"><h1>Fade & Co</h1><p>Walk in rough. Walk out sharp.</p></div><script>
let said=false;addEventListener('message',e=>{if(e.data?.target!=='imagi-preview'||said)return;said=true;const s=m=>e.source.postMessage({source:'imagi-preview',...m},e.origin);s({type:'ready',path:'/',title:'Fade'});s({type:'console',level:'error',text:"TypeError: Cannot read properties of undefined (reading 'services') at PriceList",ts:Date.now()})})</script>`
const engines=[['chromium',()=>chromium.launch()],['webkit',()=>webkit.launch()],['edge',()=>chromium.launch({channel:'msedge'})]]
const report=[]
async function open(b,vname,theme,pane){
  const phone=vname==='phone', vp=phone?{width:390,height:844}:{width:1400,height:900}
  const ctx=await b.newContext({viewport:vp,isMobile:phone,hasTouch:phone,reducedMotion:'reduce'})
  await ctx.addInitScript(([t,a,ph,pane])=>{ if(location.port!=='5173')return; localStorage.setItem('theme',t); localStorage.setItem('token',JSON.stringify({value:a.token,expires:Date.now()+864e5})); localStorage.setItem('user',JSON.stringify(a.user)); sessionStorage.setItem('imagi:ai-setup-skipped:'+a.user.id,'true'); localStorage.setItem('builderSidebarView','chat'); localStorage.setItem('builderWorkspaceSidebarCollapsed', ph&&pane==='preview'?'true':'false') },[theme,auth,phone,pane])
  const p=await ctx.newPage(); const errs=[], polls=[]
  p.on('pageerror',e=>errs.push(String(e).slice(0,160)))
  await p.route(app+'/**',r=>r.fulfill({contentType:'text/html',body:page}))
  await p.route(/\/builder\/\d+\/preview\/$/,r=>r.fulfill({json:{running:true,mode:'live',origin:app,base:'/s/tok/',url:app+'/s/tok/',cold:false}}))
  await p.route(/\/preview\/prewarm/,r=>r.fulfill({json:{}}))
  // The real answer about errors, from the real server; only the app's servers are pretend.
  await p.route(/\/preview\/status\/$/,async r=>{ const res=await r.fetch(); const j=await res.json(); if(j.app_errors)polls.push(j.app_errors.map(e=>e.state)); await r.fulfill({json:{...j,running:true,backend:{state:'ready'},frontend:{state:'ready'}}}) })
  await p.goto(`${base}/imagi/workspace/${slug}`,{waitUntil:'load',timeout:45000})
  return {ctx,p,errs,polls}
}
const over=p=>p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
for(const [ename,launch] of engines){
  let b; try{b=await launch()}catch(e){report.push({ename,launch:String(e).slice(0,200)});continue}
  for(const vname of ['desktop','phone']) for(const theme of ['light','dark']){
    if(ename==='edge'&&theme==='dark')continue
    const key=`${ename}-${vname}-${theme}`, r={key}
    try{
      db(true)
      let s=await open(b,vname,theme,'preview'); const n=s.p.getByTestId('app-error-notice')
      await n.waitFor({timeout:20000}); await s.p.waitForTimeout(ename==='chromium'&&theme==='light'?15000:1500)
      r.overflow=await over(s.p); r.text=(await n.innerText()).replace(/\n/g,' | ')
      await s.p.screenshot({path:`${out}/${key}-asks.jpg`,type:'jpeg',quality:75})
      r.openAndLeft=db(); await s.ctx.close()
      s=await open(b,vname,theme,'preview'); const m=s.p.getByTestId('app-error-notice'); await m.waitFor({timeout:20000}); r.reopened=db()
      if(theme==='light'&&ename!=='edge'){ // dismissing holds for that error
        await m.getByRole('button',{name:'Dismiss'}).click(); await s.p.waitForTimeout(1200); await s.ctx.close()
        s=await open(b,vname,theme,'preview'); await s.p.waitForTimeout(5000)
        r.dismissed={shown:await s.p.getByTestId('app-error-notice').count(),...db()}; await s.ctx.close(); db(true)
        s=await open(b,vname,theme,'preview'); await s.p.getByTestId('app-error-notice').waitFor({timeout:20000})
      }
      const f=s.p.getByTestId('app-error-notice')
      const [res]=await Promise.all([s.p.waitForResponse(/preview\/errors/),f.getByRole('button',{name:'Fix it'}).click()])
      r.pressed=await res.json(); await s.p.getByText('Imagi is fixing something').waitFor({timeout:3000}).catch(()=>{r.fixingNotSeen=true})
      await s.p.screenshot({path:`${out}/${key}-fixing.jpg`,type:'jpeg',quality:75})
      await s.p.waitForTimeout(4000); r.after=db(); r.polls=s.polls; r.errs=s.errs
      await s.p.screenshot({path:`${out}/${key}-after.jpg`,type:'jpeg',quality:75}); await s.ctx.close()
      if(vname==='phone'){ db(true); s=await open(b,vname,theme,'chat'); await s.p.waitForTimeout(6000); r.switcher=(await s.p.locator('.ws-views').first().innerText()).replace(/\n/g,' '); r.overflowChat=await over(s.p); await s.p.screenshot({path:`${out}/${key}-chat.jpg`,type:'jpeg',quality:75}); await s.ctx.close() }
    }catch(e){r.fail=String(e).slice(0,400)}
    report.push(r)
  }
  await b.close()
}
fs.writeFileSync(`${out}/report.json`,JSON.stringify(report,null,1))
