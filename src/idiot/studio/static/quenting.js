(function(){
 const $=id=>document.getElementById(id);
 function parseGates(){
   return $("gates").value.split(/\r?\n/).map(line=>line.trim()).filter(Boolean).map((line,index)=>{
     const parts=line.split(/\s+/);return {line:index+1,gate:parts[0].toLowerCase(),targets:parts.slice(1).map(Number)};
   });
 }
 $("run").addEventListener("click",async()=>{
   $("run").disabled=true;$("status").textContent="Simulating…";$("status").className="muted";
   try{
     const payload={platform:$("platform").value,qubits:Number($("qubits").value),shots:Number($("shots").value),backend:$("backend").value,gates:parseGates()};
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
     $("status").textContent="Simulation completed · no physical hardware was accessed";$("status").className="success";
   }catch(error){$("status").textContent=error.message;$("status").className="error";}
   finally{$("run").disabled=false;}
 });
 let layoutUrl=null;
 $("validate-layout").addEventListener("click",async()=>{
   $("validate-layout").disabled=true;$("layout-status").textContent="Checking layout…";
   try{
     const layout=JSON.parse($("layout-json").value);
     const response=await fetch("/api/quenting/layout",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(layout)});
     const body=await response.json();
     if(!response.ok)throw new Error(body.detail?.message||body.detail||"Layout validation failed");
     $("layout-report").textContent=JSON.stringify({layout:body.layout_report,design:body.design_report},null,2);
     $("layout-status").textContent=body.layout_report.passed?"Generic geometry checks passed":"Geometry violations found";
     $("layout-status").className=body.layout_report.passed?"success":"error";
     if(layoutUrl)URL.revokeObjectURL(layoutUrl);
     layoutUrl=URL.createObjectURL(new Blob([body.svg],{type:"image/svg+xml"}));
     $("layout-preview").src=layoutUrl;$("layout-preview").style.display="block";
   }catch(error){$("layout-status").textContent=error.message;$("layout-status").className="error";}
   finally{$("validate-layout").disabled=false;}
 });
})();