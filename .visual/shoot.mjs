import { chromium, webkit } from 'playwright'
import fs from 'node:fs'
const out=process.env.OUT, base='http://localhost:5173'
const auth=JSON.parse(fs.readFileSync('/tmp/token.json','utf8')); const slug=fs.readFileSync('/tmp/slug','utf8').trim()
fs.mkdirSync(out,{recursive:true})
const pages=[['home','/'],['about','/about'],['pricing','/payments/pricing'],['docs','/docs'],['docs-models','/docs/models'],['terms','/terms'],['signin','/auth/signin'],['register','/auth/register'],['cancel','/payments/cancel',1],['notfound','/nope'],['projects-out','/imagi/projects'],
 ['projects','/imagi/projects',1],['create','/imagi/projects',1],['connect','/imagi/connect',1],['settings','/settings',1],['settings-ai','/settings/ai-accounts',1],['workspace',`/imagi/workspace/${slug}`,1],['workspace-threads',`/imagi/workspace/${slug}`,1,'manager'],['workspace-preview',`/imagi/workspace/${slug}`,1,'preview']]
const engines=[['chromium',()=>chromium.launch()],['webkit',()=>webkit.launch()],['edge',()=>chromium.launch({channel:'msedge'})]]
const report=[]
for (const [ename,launch] of engines){
  let b; try{ b=await launch() }catch(e){ report.push({ename,launch:String(e).slice(0,200)}); continue }
  for (const [vname,vp] of [['desktop',{width:1400,height:900}],['phone',{width:390,height:844}]])
  for (const theme of ['light','dark']){
    if(ename==='edge' && theme==='dark') continue
    if(process.env.BEFORE && (ename!=='chromium' || (vname==='phone'&&theme==='dark'))) continue
    for (const [name,path,signed,mode] of pages.filter(x=>['pricing','signin','projects','create','settings','connect','docs','docs-models','terms','cancel','notfound','workspace','workspace-threads','workspace-preview'].includes(x[0]))){
      const phone=vname==='phone'
      const ctx=await b.newContext({viewport:vp,deviceScaleFactor:1,isMobile:phone,hasTouch:phone,reducedMotion:'reduce'})
      await ctx.addInitScript(([t,a,s,m,ph])=>{ localStorage.setItem('theme',t); if(s){ localStorage.setItem('token',JSON.stringify({value:a.token,expires:Date.now()+864e5})); localStorage.setItem('user',JSON.stringify(a.user)); sessionStorage.setItem('imagi:ai-setup-skipped:'+a.user.id,'true'); localStorage.setItem('builderSidebarView',m==='manager'?'manager':'chat'); if(m==='preview'||(!m&&!ph)) localStorage.setItem('builderWorkspaceSidebarCollapsed', m==='preview'?'true':'false'); else localStorage.setItem('builderWorkspaceSidebarCollapsed','false') } },[theme,auth,signed,mode,phone])
      const p=await ctx.newPage(); const errs=[]
      p.on('pageerror',e=>errs.push(String(e).slice(0,160)))
      await p.route('**/preview/config/',r=>r.fulfill({json:{mode:'live'}}))
      await p.route(/\/builder\/\d+\/preview\/$/,r=>new Promise(()=>{}))
      await p.route(/\/preview\/prewarm/,r=>r.fulfill({json:{}}))
      const key=`${ename}-${vname}-${theme}-${name}`
      try{
        await p.goto(base+path,{waitUntil:'load',timeout:45000}); await p.waitForTimeout(name.startsWith('workspace')?3500:1500)
        if(name==='create'){ await p.locator('a[href="/imagi/projects/new"]').first().click(); await p.waitForTimeout(1500) }
        const overflow=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
        if(!name.startsWith('workspace')) await p.evaluate(async()=>{for(let y=0;y<document.body.scrollHeight;y+=600){scrollTo(0,y);await new Promise(r=>setTimeout(r,60))}scrollTo(0,0)})
        await p.waitForTimeout(300)
        await p.screenshot({path:`${out}/${key}.jpg`,type:'jpeg',quality:66,fullPage:!name.startsWith('workspace')})
        report.push({key,url:p.url().replace(base,''),overflow,errs})
      }catch(e){ report.push({key,fail:String(e).slice(0,200),errs}) }
      await ctx.close()
    }
  }
  await b.close()
}
fs.writeFileSync(`${out}/report.json`,JSON.stringify(report,null,1))
