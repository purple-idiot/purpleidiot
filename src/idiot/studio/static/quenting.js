(function(){
 const $=id=>document.getElementById(id);
 let currentProjectId=null;
 async function loadProjectContext(){
   const context=$("project-context");
   try{
     const requested=new URLSearchParams(window.location.search).get("project_id");
     const listing=await fetch("/api/quenting/projects");
     const data=await listing.json();
     if(!listing.ok)throw new Error(data.detail?.message||"Could not load project list");
     const projectId=requested || data.active_project_id;
     if(!projectId){
       currentProjectId=null;
       context.textContent="No active project. Run a standalone simulation or create and activate a project in Quenting Studio to save results.";
       return;
     }
     if(projectId!==data.active_project_id)throw new Error("Activate the selected project in Quenting Studio before using project-aware workspaces.");
     const response=await fetch("/api/quenting/projects/"+encodeURIComponent(projectId));
     const project=await response.json();
     if(!response.ok)throw new Error(project.detail?.message||"Project context could not be loaded");
     if(project.status!=="active")throw new Error("Archived projects cannot receive new results.");
     currentProjectId=project.project_id;
     context.textContent="PROJECT CONTEXT · "+project.name+" · revision "+project.revision+" · "+(project.platform||"platform not selected")+" · results will be saved to this project";
     if(project.platform && Array.from($("platform").options).some(option=>option.value===project.platform)){
       $("platform").value=project.platform;
     }
   }catch(error){context.textContent="Project context unavailable · "+error.message;}
 }
 function parseGates(){
   return $("gates").value.split(/\r?\n/).map(line=>line.trim()).filter(Boolean).map((line,index)=>{
     const parts=line.split(/\s+/);return {line:index+1,gate:parts[0].toLowerCase(),targets:parts.slice(1).map(Number)};
   });
 }
 $("run").addEventListener("click",async()=>{
   $("run").disabled=true;$("status").textContent="Simulating…";$("status").className="muted";
   try{
     const payload={platform:$("platform").value,qubits:Number($("qubits").value),shots:Number($("shots").value),backend:$("backend").value,gates:parseGates(),project_id:currentProjectId};
     if(!payload.platform)throw new Error("Select a hardware architecture explicitly before simulating.");
     const response=await fetch("/api/quenting/simulate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
     const body=await response.json();
     if(!response.ok)throw new Error(body.detail?.message||body.detail||"Simulation failed");
     $("metrics").replaceChildren();
     [["QUBITS",body.qubits],["SHOTS",body.shots],["CIRCUIT DEPTH",body.depth],["ENGINE",body.backend.toUpperCase()]].forEach(([name,value])=>{
       const node=document.createElement("div");node.className="metric";node.textContent=name+" · "+value;$("metrics").appendChild(node);
     });
     $("diagram").textContent=body.diagram;
     $("counts").textContent=Object.entries(body.counts).sort((a,b)=>a[0].localeCompare(b[0])).map(([key,value])=>key+"  "+value).join("\n")||"No counts";
     $("state").textContent=body.state_summary;
     $("status").textContent="Simulation completed · no physical hardware was accessed"+(body.artifact?" · saved as "+body.artifact.artifact_id:" · no project artifact saved");$("status").className="success";
   }catch(error){$("status").textContent=error.message;$("status").className="error";}
   finally{$("run").disabled=false;}
 });
 let layoutUrl=null;
 $("validate-layout").addEventListener("click",async()=>{
   $("validate-layout").disabled=true;$("layout-status").textContent="Checking layout…";
   try{
     const layout=JSON.parse($("layout-json").value);
     layout.platform=$("platform").value;
     layout.project_id=currentProjectId;
     if(!layout.platform)throw new Error("Select a hardware architecture explicitly before validating layout.");
     const response=await fetch("/api/quenting/layout",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(layout)});
     const body=await response.json();
     if(!response.ok)throw new Error(body.detail?.message||body.detail||"Layout validation failed");
     $("layout-report").textContent=JSON.stringify({layout:body.layout_report,design:body.design_report},null,2);
     $("layout-status").textContent=(body.layout_report.passed?"Generic geometry checks passed":"Geometry violations found")+(body.artifact?" · saved as "+body.artifact.artifact_id:" · no project artifact saved");
     $("layout-status").className=body.layout_report.passed?"success":"error";
     if(layoutUrl)URL.revokeObjectURL(layoutUrl);
     layoutUrl=URL.createObjectURL(new Blob([body.svg],{type:"image/svg+xml"}));
     $("layout-preview").src=layoutUrl;$("layout-preview").style.display="block";
   }catch(error){$("layout-status").textContent=error.message;$("layout-status").className="error";}
   finally{$("validate-layout").disabled=false;}
 });
 loadProjectContext();
})();