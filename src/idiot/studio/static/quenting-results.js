(function(){
 const $=id=>document.getElementById(id);
 const state={projects:[],projectId:null,artifacts:[]};
 async function request(path,options){const r=await fetch(path,Object.assign({headers:{"Content-Type":"application/json"}},options||{}));const b=await r.json();if(!r.ok)throw new Error(b.detail?.message||b.detail||"Request failed ("+r.status+")");return b;}
 function node(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
 function show(message){$("status").textContent=message;}
 async function loadProjects(){
  const data=await request("/api/quenting/projects");state.projects=data.projects||[];
  const select=$("project-select");select.replaceChildren();
  state.projects.forEach(p=>{const o=document.createElement("option");o.value=p.project_id;o.textContent=p.name+(p.status==="archived"?" · archived":"");select.append(o);});
  const requested=new URLSearchParams(location.search).get("project_id");
  state.projectId=(requested&&state.projects.some(p=>p.project_id===requested))?requested:(data.active_project_id||"");
  select.value=state.projectId;
  if(!state.projectId){show("Create or activate a project in Quenting Studio first.");render();return;}
  await loadArtifacts();
 }
 function render(){
  const root=$("artifacts");root.replaceChildren();$("count").textContent=state.artifacts.length+" artifacts";
  if(!state.projectId){root.append(node("div","empty","No project selected."));return;}
  if(!state.artifacts.length){root.append(node("div","empty","No results saved for this project yet."));return;}
  state.artifacts.forEach(a=>{
   const card=node("article","artifact");const head=node("div","row");
   head.append(node("h3","",a.title),node("span","pill",a.classification),node("span","pill",a.artifact_type));
   card.append(head,node("p","muted",a.summary||"No summary supplied"),node("div","muted",a.created_at+" · SHA-256 "+a.content_digest.slice(0,16)+"…"));
   const actions=node("div","row");const inspect=node("button","secondary","Inspect snapshot");inspect.type="button";inspect.addEventListener("click",()=>inspectArtifact(a.artifact_id));actions.append(inspect);card.append(actions);root.append(card);
  });
 }
 async function loadArtifacts(){try{const d=await request("/api/quenting/projects/"+encodeURIComponent(state.projectId)+"/results");state.artifacts=d.artifacts||[];render();show(state.artifacts.length+" result artifact(s) loaded.");}catch(e){show(e.message);}}
 async function inspectArtifact(id){try{const a=await request("/api/quenting/results/"+encodeURIComponent(id));$("detail").replaceChildren(node("h2","",a.title));$("detail").append(node("p","muted",a.classification+" · "+a.created_at));const pre=node("pre","",JSON.stringify(a,null,2));$("detail").append(pre);}catch(e){show(e.message);}}
 $("project-select").addEventListener("change",async()=>{state.projectId=$("project-select").value;await loadArtifacts();});
 $("reload").addEventListener("click",loadArtifacts);
 $("export").addEventListener("click",()=>{if(!state.projectId){show("Select a project before exporting.");return;}location.href="/api/quenting/projects/"+encodeURIComponent(state.projectId)+"/results/export";});
 $("artifact-form").addEventListener("submit",async event=>{
  event.preventDefault();if(!state.projectId){show("Select a project before saving.");return;}
  const button=$("save");button.disabled=true;
  try{
   const data=JSON.parse($("data").value),provenance=JSON.parse($("provenance").value);
   const result=await request("/api/quenting/projects/"+encodeURIComponent(state.projectId)+"/results",{method:"POST",body:JSON.stringify({title:$("title").value,artifact_type:$("type").value,classification:$("classification").value,summary:$("summary").value,data,provenance})});
   show("Saved immutable result "+result.artifact_id+" · digest "+result.content_digest);
   $("title").value="";$("summary").value="";await loadArtifacts();await inspectArtifact(result.artifact_id);
  }catch(e){show("Could not save result: "+e.message);}
  finally{button.disabled=false;}
 });
 loadProjects().catch(e=>show(e.message));
})();