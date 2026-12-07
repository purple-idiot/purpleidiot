(function(){
  const $ = id => document.getElementById(id);
  const state = { projects: [], activeProjectId: null, selectedProjectId: null, workspaces: [], artifacts: [] };

  async function request(path, options){
    const response = await fetch(path, Object.assign({headers:{"Content-Type":"application/json"}}, options || {}));
    const body = await response.json();
    if(!response.ok) throw new Error(body.detail?.message || body.detail || "Request failed ("+response.status+")");
    return body;
  }

  function element(tag, className, text){
    const node = document.createElement(tag);
    if(className) node.className = className;
    if(text !== undefined) node.textContent = text;
    return node;
  }

  function selectedProject(){
    return state.projects.find(project => project.project_id === state.selectedProjectId) || null;
  }

  function renderProjects(){
    const list = $("project-list");
    list.replaceChildren();
    $("project-count").textContent = state.projects.length + (state.projects.length === 1 ? " project" : " projects");
    if(!state.projects.length){
      list.append(element("div","empty","No projects yet. Create one to begin."));
      return;
    }
    state.projects.forEach(project => {
      const card = element("article","project"+(project.project_id === state.selectedProjectId ? " selected" : ""));
      const head = element("div","project-head");
      const details = document.createElement("div");
      details.append(element("strong","",project.name));
      details.append(element("small","",project.workspace_type+" · revision "+project.revision));
      const pill = element("span","pill"+(project.project_id === state.activeProjectId ? " ready" : ""),project.status === "archived" ? "ARCHIVED" : (project.project_id === state.activeProjectId ? "ACTIVE" : "AVAILABLE"));
      head.append(details,pill);card.append(head);
      if(project.description) card.append(element("p","muted",project.description));
      const actions = element("div","actions");
      const inspect = element("button","secondary","INSPECT");
      inspect.type = "button";inspect.addEventListener("click",()=>selectProject(project.project_id));
      actions.append(inspect);
      card.append(actions);list.append(card);
    });
  }

  function renderSelectedProject(){
    const project = selectedProject();
    const actions = $("project-actions");actions.replaceChildren();
    $("revision-list").replaceChildren();
    if(!project){
      $("project-detail-heading").textContent = "No project selected";
      $("project-detail-summary").textContent = "Create or inspect a project to review its lifecycle and history.";
      $("revision-count").textContent = "—";
      $("revision-list").append(element("div","empty","Select a project to inspect its history."));
      state.artifacts=[];renderArtifacts();
      return;
    }
    $("project-detail-heading").textContent = project.name;
    $("project-detail-summary").textContent =
      project.workspace_type+" · revision "+project.revision+" · "+
      (project.platform ? "platform: "+project.platform : "platform not selected")+
      " · "+project.status;
    if(project.project_id !== state.activeProjectId && project.status !== "archived"){
      const activate = element("button","","MAKE ACTIVE");
      activate.type="button";activate.addEventListener("click",()=>activateProject(project.project_id));actions.append(activate);
    } else if(project.project_id === state.activeProjectId){
      actions.append(element("span","pill ready","ACTIVE PROJECT"));
    }
    if(project.status === "archived"){
      const restore = element("button","","RESTORE");
      restore.type="button";restore.addEventListener("click",()=>restoreProject(project.project_id));actions.append(restore);
    } else {
      const archive = element("button","secondary","ARCHIVE");
      archive.type="button";archive.addEventListener("click",()=>archiveProject(project.project_id));actions.append(archive);
    }
    if(project.status !== "archived"){
      const edit = element("button","secondary","EDIT METADATA");
      edit.type="button";edit.addEventListener("click",()=>editProject(project));actions.append(edit);
    }
    loadRevisions(project.project_id);
    loadArtifacts(project.project_id);
  }

  async function selectProject(projectId){
    try{
      const project = await request("/api/quenting/projects/"+encodeURIComponent(projectId));
      state.selectedProjectId = project.project_id;
      renderProjects();renderSelectedProject();renderWorkspaces();
      $("project-status").textContent = "Project selected for inspection. Activate it to use project-aware workspaces.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  async function loadProjects(){
    try{
      const result = await request("/api/quenting/projects");
      state.projects = result.projects || [];
      state.activeProjectId = result.active_project_id;
      state.selectedProjectId = state.activeProjectId;
      renderProjects();renderSelectedProject();renderWorkspaces();
      $("project-status").textContent = state.projects.length+" local project(s) loaded.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  async function loadRevisions(projectId){
    try{
      const result = await request("/api/quenting/projects/"+encodeURIComponent(projectId)+"/revisions");
      $("revision-count").textContent = result.revisions.length+" revisions";
      $("revision-list").replaceChildren();
      result.revisions.slice().reverse().forEach(revision=>{
        const row=element("div","revision");
        const title=element("strong","", "v"+revision.revision+" · "+revision.action);
        row.append(title,element("div","",revision.recorded_at));
        const snapshot=revision.snapshot || {};
        row.append(element("div","",snapshot.workspace_type+" · "+(snapshot.platform || "no platform selected")+" · "+snapshot.status));
        $("revision-list").append(row);
      });
    }catch(error){$("revision-list").textContent=error.message;}
  }

  async function activateProject(projectId){
    try{
      await request("/api/quenting/projects/"+encodeURIComponent(projectId)+"/activate",{method:"POST"});
      state.activeProjectId=projectId;state.selectedProjectId=projectId;
      await loadProjects();
      $("project-status").textContent="Active project changed.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  async function archiveProject(projectId){
    if(!window.confirm("Archive this project? Its metadata and revision history will be retained.")) return;
    try{
      await request("/api/quenting/projects/"+encodeURIComponent(projectId)+"/archive",{method:"POST"});
      await loadProjects();await selectProject(projectId);
      $("project-status").textContent="Project archived. Revision history retained.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  async function restoreProject(projectId){
    try{
      await request("/api/quenting/projects/"+encodeURIComponent(projectId)+"/restore",{method:"POST"});
      await loadProjects();await selectProject(projectId);
      $("project-status").textContent="Project restored. Activate it explicitly when ready.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  async function editProject(project){
    const name=window.prompt("Project name",project.name);
    if(name===null)return;
    const description=window.prompt("Project description",project.description || "");
    if(description===null)return;
    const platform=window.prompt("Platform (leave blank to keep unset)",project.platform || "");
    if(platform===null)return;
    try{
      await request("/api/quenting/projects/"+encodeURIComponent(project.project_id),{
        method:"PATCH",body:JSON.stringify({name,description,platform:platform.trim() || null})
      });
      await loadProjects();await selectProject(project.project_id);
      $("project-status").textContent="Project metadata saved as a new revision.";
    }catch(error){$("project-status").textContent=error.message;}
  }

  $("create-project-form").addEventListener("submit",async event=>{
    event.preventDefault();
    const button=$("create-project");button.disabled=true;
    try{
      const payload={
        name:$("project-name").value,
        description:$("project-description").value,
        workspace_type:$("workspace-type").value,
      };
      const platform=$("project-platform").value.trim();
      if(platform)payload.platform=platform;
      const project=await request("/api/quenting/projects",{method:"POST",body:JSON.stringify(payload)});
      $("create-project-form").reset();
      await loadProjects();await selectProject(project.project_id);
      $("project-status").textContent="Project created. Activate it explicitly to open a workspace.";
    }catch(error){$("project-status").textContent=error.message;}
    finally{button.disabled=false;}
  });

  function renderWorkspaces(){
    const grid=$("workspace-grid");grid.replaceChildren();
    const project=selectedProject();
    const active=project && project.project_id===state.activeProjectId && project.status!=="archived";
    $("workspace-notice").textContent = active
      ? "Active project: "+project.name+". Interactive workspaces open with this project context. Results are not yet persisted as project artifacts; that is Q11.3."
      : "Select and activate a project before opening a project-aware workspace. Hardware connections remain separate and require explicit adapter selection.";
    state.workspaces.forEach(workspace=>{
      const card=element("article","workspace");
      const head=element("div","project-head");
      head.append(element("h3","",workspace.name));
      head.append(element("span","pill"+(workspace.status==="interactive"?" ready":" api"),workspace.status==="interactive"?"STUDIO UI":"PYTHON API"));
      card.append(head,element("p","",workspace.summary),element("div","module",workspace.module));
      const actions=element("div","actions");
      if(workspace.status==="interactive"){
        const link=element("a","button", "OPEN WORKSPACE ↗");
        if(active){
          const parts=workspace.href.split("#");
          link.href=parts[0]+(parts[0].includes("?")?"&":"?")+"project_id="+encodeURIComponent(project.project_id)+(parts[1]?"#"+parts[1]:"");
        } else link.href="#";
        if(!active){link.setAttribute("aria-disabled","true");link.className="button secondary";link.addEventListener("click",event=>{event.preventDefault();$("project-status").textContent="Activate a project before opening this workspace.";});}
        actions.append(link);
      } else {
        const info=element("button","secondary","VIEW API STATUS");
        info.type="button";info.addEventListener("click",()=>{
          $("workspace-notice").textContent=workspace.name+": "+workspace.summary+" Module: "+workspace.module+". A dedicated UI surface is not exposed in this milestone.";
        });
        actions.append(info);
      }
      card.append(actions);grid.append(card);
    });
    $("workspace-count").textContent=state.workspaces.length+" workspaces";
  }

  async function loadArtifacts(projectId){
    try{
      const result=await request("/api/quenting/projects/"+encodeURIComponent(projectId)+"/artifacts");
      state.artifacts=result.artifacts || [];
      renderArtifacts();
    }catch(error){
      $("artifact-list").textContent=error.message;
      $("artifact-count").textContent="Unavailable";
    }
  }

  function renderArtifacts(){
    const list=$("artifact-list");list.replaceChildren();
    $("artifact-count").textContent=state.artifacts.length+" artifact(s)";
    if(!state.artifacts.length)list.append(element("div","empty","No saved results yet. Run a project-aware simulation or layout check."));
    state.artifacts.forEach(artifact=>{
      const card=element("article","project");
      const head=element("div","project-head");
      const title=element("div");
      title.append(element("strong","","#"+artifact.sequence+" · "+artifact.kind+" · "+artifact.title));
      title.append(element("small","",artifact.created_at+" · "+artifact.evidence_class));
      head.append(title,element("span","pill"+(artifact.integrity_verified?" ready":" api"),artifact.integrity_verified?"PAYLOAD VERIFIED":"INTEGRITY ISSUE"));
      card.append(head,element("small","", "SHA-256 · "+artifact.payload_sha256));
      const actions=element("div","actions");
      const view=element("button","secondary","VIEW PAYLOAD");
      view.type="button";view.addEventListener("click",()=>previewArtifact(artifact.artifact_id));
      const download=element("button","secondary","EXPORT JSON");
      download.type="button";download.addEventListener("click",()=>exportArtifact(artifact.artifact_id));
      actions.append(view,download);card.append(actions);list.append(card);
    });
    ["baseline-artifact","candidate-artifact"].forEach(id=>{
      const select=$(id),previous=select.value;select.replaceChildren();
      state.artifacts.forEach(artifact=>{
        const option=document.createElement("option");
        option.value=artifact.artifact_id;
        option.textContent="#"+artifact.sequence+" · "+artifact.kind+" · "+artifact.title;
        select.append(option);
      });
      if(state.artifacts.some(item=>item.artifact_id===previous))select.value=previous;
    });
    const active=state.selectedProjectId===state.activeProjectId && selectedProject() && selectedProject().status==="active";
    $("compare-button").disabled=!active || state.artifacts.length<2;
  }

  async function previewArtifact(artifactId){
    try{
      const artifact=await request("/api/quenting/projects/"+encodeURIComponent(state.selectedProjectId)+"/artifacts/"+encodeURIComponent(artifactId));
      $("artifact-preview").textContent=JSON.stringify(artifact,null,2);
      $("artifact-status").textContent="Payload digest verified before display.";
    }catch(error){$("artifact-status").textContent=error.message;}
  }

  async function exportArtifact(artifactId){
    try{
      const response=await fetch("/api/quenting/projects/"+encodeURIComponent(state.selectedProjectId)+"/artifacts/"+encodeURIComponent(artifactId)+"/export");
      if(!response.ok){const body=await response.json();throw new Error(body.detail?.message||"Export failed");}
      const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement("a");
      link.href=url;link.download="quenting-artifact-"+artifactId+".json";
      document.body.append(link);link.click();link.remove();URL.revokeObjectURL(url);
      $("artifact-status").textContent="Verified JSON artifact exported.";
    }catch(error){$("artifact-status").textContent=error.message;}
  }

  $("compare-form").addEventListener("submit",async event=>{
    event.preventDefault();
    const project=selectedProject();
    if(!project || project.project_id!==state.activeProjectId || project.status!=="active"){
      $("artifact-status").textContent="Activate the selected project before creating a comparison.";return;
    }
    const baseline=$("baseline-artifact").value,candidate=$("candidate-artifact").value;
    if(!baseline || !candidate || baseline===candidate){
      $("artifact-status").textContent="Choose two different artifacts.";return;
    }
    const button=$("compare-button");button.disabled=true;
    try{
      const result=await request("/api/quenting/projects/"+encodeURIComponent(project.project_id)+"/comparisons",{
        method:"POST",
        body:JSON.stringify({
          baseline_artifact_id:baseline,
          candidate_artifact_id:candidate,
          metrics:[{
            name:$("metric-name").value,
            path:$("metric-path").value,
            direction:$("metric-direction").value,
            unit:$("metric-unit").value,
          }],
        }),
      });
      $("artifact-status").textContent="Comparison saved as artifact "+result.artifact_id+".";
      await loadArtifacts(project.project_id);
      await previewArtifact(result.artifact_id);
    }catch(error){$("artifact-status").textContent=error.message;}
    finally{button.disabled=state.artifacts.length<2;}
  });

  async function loadWorkspaces(){
    try{
      const result=await request("/api/quenting/studio/workspaces");
      state.workspaces=result.workspaces || [];renderWorkspaces();
    }catch(error){$("workspace-grid").textContent=error.message;}
  }

  Promise.all([loadProjects(),loadWorkspaces()]);
})();