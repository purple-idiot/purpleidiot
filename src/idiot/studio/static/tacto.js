(function () {
  const $ = (id) => document.getElementById(id);
  let product = null;
  const sections = ["overview","requirements","architecture","bom","supply-chain","verification","manufacturing","quality","changes"];
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  async function api(path, options) {
    const response = await fetch(path, Object.assign({headers:{"Content-Type":"application/json"}}, options || {}));
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail && data.detail.message ? data.detail.message : "Request failed");
    return data;
  }
  function notice(message, error) {
    $("notice").textContent = message;
    $("notice").classList.toggle("error", !!error);
    $("notice").classList.remove("hidden");
    window.scrollTo({top:0,behavior:"smooth"});
  }
  function list(target, items, render) {
    $(target).innerHTML = items.length ? items.map(render).join("") : '<div class="empty-list">No records yet.</div>';
  }
  function record(title, detail, meta) {
    return '<article class="record"><strong>'+esc(title)+'</strong><p>'+esc(detail)+'</p><div class="record-meta">'+esc(meta || "")+'</div></article>';
  }
  function selectSection(name) {
    sections.forEach((section) => {
      $(section+"-section").classList.toggle("hidden", section !== name);
      const button = document.querySelector('[data-section="'+section+'"]');
      if (button) button.classList.toggle("active", section === name);
    });
    $("section-title").textContent = ({overview:"Product overview",requirements:"Requirements",architecture:"Architecture",bom:"Bill of materials",verification:"Verification",manufacturing:"Manufacturing",quality:"Quality management",changes:"Engineering change control","supply-chain":"CRM & ERP"})[name];
    $("section-kicker").textContent = "PRODUCT / "+name.toUpperCase();
  }
  function render() {
    if (!product) return;
    $("empty-state").classList.add("hidden");
    $("product-workspace").classList.remove("hidden");
    $("product-meta").textContent = product.product_type.toUpperCase()+" · "+product.status.toUpperCase();
    $("revision-chip").textContent = "PRODUCT REV "+product.current_revision+" · BOM REV "+product.current_bom_revision;
    $("product-type").textContent = product.product_type.toUpperCase()+" / "+product.status.toUpperCase();
    $("product-description").textContent = product.description || "No product description has been added.";
    $("product-name-edit").value = product.name;
    $("product-family-edit").value = product.family || "";
    $("product-status-edit").value = product.status;
    $("product-description-edit").value = product.description || "";
    $("specification-count").textContent = product.specifications.length+" RECORDS";
    list("specification-list",product.specifications,(x)=>record(x.key,x.value+(x.unit?" "+x.unit:""),x.category.toUpperCase()+" · "+x.notes));
    const metrics = [
      ["REQUIREMENTS",product.requirements.length],["ARCHITECTURE COMPONENTS",product.architecture_components.length],
      ["BOM ITEMS",product.bom_items.length],["VERIFICATION CASES",product.verification_cases.length],
      ["NCR RECORDS",product.nonconformance_reports.length],["CAPA RECORDS",product.capa_records.length],
      ["CHANGE REQUESTS",product.change_requests.length],["CHANGE ORDERS",product.change_orders.length],["VERIFICATION RUNS",product.verification_runs.length],["LIFECYCLE GATES",product.lifecycle_gates.length],["MANUFACTURING OPS",product.manufacturing_operations.length],["PILOT LOTS",product.pilot_lots.length]
    ];
    $("metrics").innerHTML = metrics.map((x)=>'<div class="metric"><strong>'+x[1]+'</strong><span>'+x[0]+'</span></div>').join("");
    $("lifecycle").innerHTML = ["concept","feasibility","evt","dvt","pvt","mp"].map((stage,i)=>{const gate=product.lifecycle_gates.find((x)=>x.stage===stage);const review=gate&&product.lifecycle_gate_reviews.find((x)=>x.gate_id===gate.gate_id);return '<div class="life-step">'+stage.toUpperCase()+'<small>'+(review?review.decision.toUpperCase():"GATE "+String(i+1).padStart(2,"0"))+'</small></div>';}).join("");
    $("requirement-count").textContent = product.requirements.length+" RECORDS";
    list("requirement-list",product.requirements,(x)=>record(x.title,x.statement,x.priority.toUpperCase()+" · "+x.status.toUpperCase()));
    $("component-count").textContent = product.architecture_components.length+" RECORDS";
    $("subsystem-count").textContent = product.subsystems.length+" RECORDS";
    list("component-list",product.architecture_components,(x)=>record(x.name,x.description||x.component_type,x.discipline.toUpperCase()+" · "+x.component_type+" · "+(product.subsystems.find((s)=>s.subsystem_id===x.subsystem_id)||{}).name));
    list("subsystem-list",product.subsystems,(x)=>record(x.name,x.description||x.category,x.category.toUpperCase()+" · "+x.requirement_ids.length+" REQUIREMENTS"));
    const requirementOptions = product.requirements.map((x)=>'<option value="'+esc(x.requirement_id)+'">'+esc(x.title)+'</option>').join("");
    $("subsystem-requirements").innerHTML = requirementOptions;
    $("component-requirements").innerHTML = requirementOptions;
    $("component-subsystem").innerHTML = product.subsystems.map((x)=>'<option value="'+esc(x.subsystem_id)+'">'+esc(x.name)+'</option>').join("");
    $("component-form").querySelector("button").disabled = product.subsystems.length === 0;
    $("bom-count").textContent = product.bom_items.length+" ITEMS · REV "+product.current_bom_revision;
    list("bom-list",product.bom_items,(x)=>{
      const component=product.architecture_components.find((item)=>item.component_id===x.component_id)||{};
      const supplierSummary=x.supplier_sources.map((s)=>s.name+(s.supplier_part_number?" · "+s.supplier_part_number:"")).join(", ");
      return record(component.name||x.component_id,x.quantity+" "+x.unit,
        x.lifecycle_status.toUpperCase()+(supplierSummary?" · "+supplierSummary:""));
    });
    $("bom-component").innerHTML = product.architecture_components.map((x)=>'<option value="'+esc(x.component_id)+'">'+esc(x.name+" · "+x.component_type)+'</option>').join("");
    $("bom-alternates").innerHTML = product.bom_items.map((x)=>'<option value="'+esc(x.bom_item_id)+'">'+esc((product.architecture_components.find((item)=>item.component_id===x.component_id)||{}).name||x.component_id)+'</option>').join("");
    $("bom-item-form").querySelector("button").disabled = product.architecture_components.length === 0;
    list("verification-list",product.verification_cases,(x)=>record(x.title,x.objective,x.method.toUpperCase()+" · "+x.procedure_steps.length+" STEPS · "+x.acceptance_criteria.length+" CRITERIA"));
    $("verification-requirements").innerHTML = product.requirements.map((x)=>'<option value="'+esc(x.requirement_id)+'">'+esc(x.title)+'</option>').join("");
    $("verification-case-select").innerHTML = product.verification_cases.map((x)=>'<option value="'+esc(x.verification_case_id)+'">'+esc(x.title)+'</option>').join("");
    $("verification-run-form").querySelector("button").disabled = product.verification_cases.length === 0;
    list("verification-run-list",product.verification_runs,(x)=>record(x.outcome.toUpperCase()+" · "+x.executed_by,x.actual_result,x.environment));
    list("lifecycle-gate-list",product.lifecycle_gates,(x)=>record(x.title,x.description||x.stage.toUpperCase(),x.stage.toUpperCase()+" · "+x.entry_criteria.length+" ENTRY / "+x.exit_criteria.length+" EXIT"));
    list("lifecycle-review-list",product.lifecycle_gate_reviews,(x)=>record(x.decision.toUpperCase(),x.rationale,x.reviewed_by));
    $("lifecycle-review-gate").innerHTML = product.lifecycle_gates.map((x)=>'<option value="'+esc(x.gate_id)+'">'+esc(x.title)+'</option>').join("");
    const reviewGate=product.lifecycle_gates.find((x)=>x.gate_id===$("lifecycle-review-gate").value)||product.lifecycle_gates[0];
    $("lifecycle-met-criteria").innerHTML = reviewGate ? reviewGate.entry_criteria.concat(reviewGate.exit_criteria).map((x)=>'<option value="'+esc(x.criterion_id)+'">'+esc(x.description)+'</option>').join("") : "";
    $("lifecycle-gate-review-form").querySelector("button").disabled = product.lifecycle_gates.length===0;
    list("manufacturing-list",product.manufacturing_assessments.concat(product.manufacturing_operations,product.work_instructions,product.tooling_records,product.pilot_lots,product.production_readiness_reviews),(x)=>record(x.title||x.name||x.lot_number||x.implementation_summary,x.finding||x.description||x.work_center||x.outcome||x.rationale||x.steps&&x.steps.join("; "),x.severity||x.status||x.decision||("SEQUENCE "+x.sequence)));
    $("work-instruction-operation").innerHTML = product.manufacturing_operations.map((x)=>'<option value="'+esc(x.operation_id)+'">'+esc(x.sequence+" · "+x.name)+'</option>').join("");
    $("work-instruction-form").querySelector("button").disabled = product.manufacturing_operations.length === 0;
    $("ncr-count").textContent = product.nonconformance_reports.length+" NCR";
    $("capa-count").textContent = product.capa_records.length+" CAPA";
    list("ncr-list",product.nonconformance_reports,(x)=>record(x.title,x.description,x.severity.toUpperCase()+" · "+x.status.toUpperCase()));
    list("capa-list",product.capa_records,(x)=>record(x.title,x.root_cause,x.status.toUpperCase()+" · "+x.owner));
    $("capa-ncr-select").innerHTML = product.nonconformance_reports.map((x)=>'<option value="'+esc(x.ncr_id)+'">'+esc(x.title)+'</option>').join("");
    $("capa-form").querySelector('button').disabled = product.nonconformance_reports.length === 0;
    $("change-count").textContent = product.change_requests.length+" REQUESTS";
    $("order-count").textContent = product.change_orders.length+" ORDERS";
    $("change-list").innerHTML = product.change_requests.length ? product.change_requests.map((x)=>'<article class="record"><strong>'+esc(x.title)+'</strong><p>'+esc(x.reason)+'</p><div class="record-meta">'+esc(x.status.toUpperCase()+" · "+x.requested_by)+(x.status==="submitted"?' <button type="button" class="decision-button" data-decision="approved" data-request="'+esc(x.request_id)+'">Approve</button> <button type="button" class="decision-button" data-decision="rejected" data-request="'+esc(x.request_id)+'">Reject</button>':'')+'</div></article>').join("") : '<div class="empty-list">No records yet.</div>';
    list("order-list",product.change_orders,(x)=>record(x.implementation_summary,x.implemented_by,x.status.toUpperCase()));
    $("order-request-select").innerHTML = product.change_requests.filter((x)=>x.status==="approved"&&!product.change_orders.some((o)=>o.request_id===x.request_id)).map((x)=>'<option value="'+esc(x.request_id)+'">'+esc(x.title)+'</option>').join("");
    $("order-form").querySelector('button').disabled = !$("order-request-select").options.length;
    $("product-select").value = product.product_id;
  }
  async function loadProducts(selectId) {
    const products = await api("/api/tacto/products");
    $("product-select").innerHTML = '<option value="">Choose a product…</option>'+products.map((x)=>'<option value="'+esc(x.product_id)+'">'+esc(x.name)+'</option>').join("");
    if (selectId) await loadProduct(selectId);
    else if (products.length) await loadProduct(products[0].product_id);
    else { product = null; $("empty-state").classList.remove("hidden"); $("product-workspace").classList.add("hidden"); }
  }
  async function loadProduct(id) { product = await api("/api/tacto/products/"+encodeURIComponent(id)); render(); await refreshSupplyChain(); }
  async function refreshSupplyChain() {
    if (!product) return;
    const base="/api/tacto/products/"+encodeURIComponent(product.product_id);
    const supply=base+"/supply-chain", procurement=base+"/procurement";
    const [contacts,links,stock,movements,quotes,orders,receipts]=await Promise.all([
      api("/api/tacto/contacts"),api(supply+"/suppliers"),api(supply+"/stock"),api(supply+"/movements"),
      api(procurement+"/quotes"),api(procurement+"/purchase-orders"),api(procurement+"/goods-receipts")
    ]);
    $("contact-count").textContent=contacts.length+" CONTACTS";
    list("contact-list",contacts,(x)=>record(x.company_name,x.contact_name+" · "+x.contact_type.toUpperCase(),[x.email,x.phone].filter(Boolean).join(" · ")));
    $("supplier-link-count").textContent=links.length+" LINKS";
    list("supplier-link-list",links,(x)=>record(x.supplier.company_name,x.supplier.contact_name+" · "+x.supplier_part_number,[x.quoted_unit_cost==null?"No quote":x.quoted_unit_cost+" "+x.currency,x.lead_time_days==null?"":x.lead_time_days+" days"].filter(Boolean).join(" · ")));
    $("stock-count").textContent=stock.length+" STOCK ROWS";
    list("stock-report-list",stock,(x)=>record(x.component_name+" · "+x.warehouse,"On hand "+x.on_hand+" "+x.unit+" · Reserved "+x.reserved+" · Available "+x.available,"Incoming "+x.incoming+" · Shortage for one build "+Math.max(0,Number(x.required_per_product)-Number(x.available))));
    $("movement-count").textContent=movements.length+" MOVEMENTS";
    list("movement-list",movements.slice().reverse(),(x)=>record(x.movement_type.toUpperCase()+" · "+x.quantity+" "+x.unit,x.reference||x.notes,x.warehouse+" · "+x.recorded_at));
    $("quote-count").textContent=quotes.length+" QUOTES";
    list("quote-list",quotes.slice().reverse(),(x)=>record(x.supplier_company+" · "+x.unit_price+" "+x.currency,x.supplier_part_number||x.quote_reference,(x.lead_time_days==null?"Lead time n/a":x.lead_time_days+" days")+" · MOQ "+x.minimum_order_quantity));
    $("po-count").textContent=orders.length+" ORDERS";
    list("purchase-order-list",orders.slice().reverse(),(x)=>record(x.order_number+" · "+x.status.toUpperCase(),x.supplier_company,x.lines.length+" lines · "+x.currency+" · "+x.lines.reduce((n,line)=>n+Number(line.quantity)*Number(line.unit_price),0).toFixed(2)));
    $("grn-count").textContent=receipts.length+" RECEIPTS";
    list("goods-receipt-list",receipts.slice().reverse(),(x)=>record(x.receipt_number+" · "+x.supplier_company,"PO "+orders.find((o)=>o.purchase_order_id===x.purchase_order_id)?.order_number,x.lines.length+" lines · "+x.received_at));
    const bomOptions=product.bom_items.map((x)=>{const component=product.architecture_components.find((c)=>c.component_id===x.component_id);return '<option value="'+esc(x.bom_item_id)+'">'+esc((component?component.name:"Component")+" · "+x.quantity+" "+x.unit)+'</option>';}).join("");
    ["supplier-bom-item","stock-bom-item","quote-bom-item","compare-bom-item"].forEach((id)=>$(id).innerHTML=bomOptions);
    const supplierOptions=contacts.filter((x)=>["supplier","manufacturer","distributor"].includes(x.contact_type)).map((x)=>'<option value="'+esc(x.contact_id)+'">'+esc(x.company_name+" — "+x.contact_name)+'</option>').join("");
    $("supplier-contact").innerHTML=supplierOptions;
    $("quote-contact").innerHTML=supplierOptions;
    $("po-quotes").innerHTML=quotes.filter((x)=>x.status==="active").map((x)=>'<option value="'+esc(x.quote_id)+'">'+esc(x.supplier_company+" · "+x.unit_price+" "+x.currency+" · "+x.supplier_part_number)+'</option>').join("");
    const openOrders=orders.filter((x)=>["draft","issued","partially_received"].includes(x.status));
    const orderOptions=openOrders.map((x)=>'<option value="'+esc(x.purchase_order_id)+'">'+esc(x.order_number+" · "+x.supplier_company+" · "+x.status)+'</option>').join("");
    $("po-action-select").innerHTML=orderOptions;
    const receivable=orders.filter((x)=>["issued","partially_received"].includes(x.status));
    $("receipt-order-select").innerHTML=receivable.map((x)=>'<option value="'+esc(x.purchase_order_id)+'">'+esc(x.order_number+" · "+x.supplier_company)+'</option>').join("");
    const selectedOrder=receivable.find((x)=>x.purchase_order_id===$("receipt-order-select").value)||receivable[0];
    $("receipt-line-select").innerHTML=selectedOrder?selectedOrder.lines.filter((line)=>Number(line.quantity)>Number(line.received_quantity)).map((line)=>'<option value="'+esc(line.line_id)+'">'+esc(line.description+" · outstanding "+(Number(line.quantity)-Number(line.received_quantity))+" "+line.unit)+'</option>').join(""):"";
    $("supplier-link-form").querySelector("button").disabled=!product.bom_items.length||!contacts.some((x)=>["supplier","manufacturer","distributor"].includes(x.contact_type));
    $("stock-movement-form").querySelector("button").disabled=!product.bom_items.length;
    $("quote-form").querySelector("button").disabled=!product.bom_items.length||!contacts.some((x)=>["supplier","manufacturer","distributor"].includes(x.contact_type));
    $("purchase-order-form").querySelector("button").disabled=!quotes.some((x)=>x.status==="active");
  }
  function formData(form) {
    const data = Object.fromEntries(new FormData(form).entries());
    form.querySelectorAll("select[multiple]").forEach((select) => {
      data[select.name] = Array.from(select.selectedOptions).map((option) => option.value);
    });
    return data;
  }
  $("module-nav").addEventListener("click",(event)=>{const button=event.target.closest("[data-section]");if(button)selectSection(button.dataset.section);});
  $("stock-bom-item").addEventListener("change",()=>{const item=product&&product.bom_items.find((x)=>x.bom_item_id===$("stock-bom-item").value);if(item)$("stock-movement-form").elements.unit.value=item.unit;});
  $("product-select").addEventListener("change",(event)=>{if(event.target.value)loadProduct(event.target.value).catch((e)=>notice(e.message,true));});
  function openDialog() { $("new-product-dialog").showModal(); }
  $("new-product-open").addEventListener("click",openDialog);
  $("empty-create").addEventListener("click",openDialog);
  $("close-dialog").addEventListener("click",()=>$("new-product-dialog").close());
  $("new-product-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const created=await api("/api/tacto/products",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});$("new-product-dialog").close();event.currentTarget.reset();await loadProducts(created.product_id);notice("Product workspace created.");}catch(e){notice(e.message,true);}});
  $("product-details-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const data=formData(event.currentTarget);product=await api("/api/tacto/products/"+product.product_id,{method:"PUT",body:JSON.stringify(data)});render();notice("Product revision saved.");}catch(e){notice(e.message,true);}});
  $("specification-form").addEventListener("submit",async(event)=>{event.preventDefault();try{product=await api("/api/tacto/products/"+product.product_id+"/specifications",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});event.currentTarget.reset();render();notice("Product specification saved.");}catch(e){notice(e.message,true);}});
  $("requirement-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const result=await api("/api/tacto/products/"+product.product_id+"/requirements",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});product=result;event.currentTarget.reset();render();notice("Requirement saved.");}catch(e){notice(e.message,true);}});
  $("bom-item-form").addEventListener("submit",async(event)=>{
    event.preventDefault();
    try {
      const data=formData(event.currentTarget);
      const supplierName=String(data.supplier_name||"").trim();
      data.supplier_sources=supplierName?[{
        name:supplierName,
        supplier_part_number:data.supplier_part_number||"",
        lifecycle_status:data.supplier_lifecycle_status||"active",
        unit_cost:data.unit_cost===""?null:Number(data.unit_cost),
        currency:data.currency||"",
        lead_time_days:data.lead_time_days===""?null:Number(data.lead_time_days)
      }]:[];
      data.quantity=Number(data.quantity);
      data.lead_time_days=data.lead_time_days===""?null:Number(data.lead_time_days);
      data.reference_designators=String(data.reference_designators||"").split(",").map((x)=>x.trim()).filter(Boolean);
      delete data.supplier_name; delete data.supplier_part_number; delete data.supplier_lifecycle_status;
      delete data.unit_cost; delete data.currency; delete data.lead_time_days;
      product=await api("/api/tacto/products/"+product.product_id+"/bom-items",{method:"POST",body:JSON.stringify(data)});
      event.currentTarget.reset(); render(); await refreshSupplyChain(); notice("BOM item saved.");
    } catch(e) { notice(e.message,true); }
  });
  $("subsystem-form").addEventListener("submit",async(event)=>{
    event.preventDefault();
    try {
      product=await api("/api/tacto/products/"+product.product_id+"/subsystems",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});
      event.currentTarget.reset(); render(); notice("Subsystem saved.");
    } catch(e) { notice(e.message,true); }
  });
  $("component-form").addEventListener("submit",async(event)=>{
    event.preventDefault();
    try {
      const data=formData(event.currentTarget);
      data.interfaces=String(data.interfaces||"").split(",").map((x)=>x.trim()).filter(Boolean);
      product=await api("/api/tacto/products/"+product.product_id+"/architecture-components",{method:"POST",body:JSON.stringify(data)});
      event.currentTarget.reset(); render(); notice("Architecture component saved.");
    } catch(e) { notice(e.message,true); }
  });
  $("ncr-form").addEventListener("submit",async(event)=>{event.preventDefault();try{product=await api("/api/tacto/products/"+product.product_id+"/ncr",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});event.currentTarget.reset();render();notice("Nonconformance report recorded.");}catch(e){notice(e.message,true);}});
  $("capa-form").addEventListener("submit",async(event)=>{event.preventDefault();try{product=await api("/api/tacto/products/"+product.product_id+"/capa",{method:"POST",body:JSON.stringify(Object.assign(formData(event.currentTarget),{ncr_ids:[formData(event.currentTarget).ncr_id]}))});event.currentTarget.reset();render();notice("CAPA record created.");}catch(e){notice(e.message,true);}});

  $("change-list").addEventListener("click",async(event)=>{const button=event.target.closest("[data-decision]");if(!button)return;const rationale=window.prompt("Record the decision rationale:");if(!rationale)return;const decided_by=window.prompt("Reviewer name:");if(!decided_by)return;try{product=await api("/api/tacto/products/"+product.product_id+"/change-requests/"+button.dataset.request+"/decision",{method:"POST",body:JSON.stringify({decision:button.dataset.decision,decided_by,rationale})});render();notice("Change request "+button.dataset.decision+".");}catch(e){notice(e.message,true);}});
  $("order-form").addEventListener("submit",async(event)=>{event.preventDefault();try{product=await api("/api/tacto/products/"+product.product_id+"/change-orders",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});event.currentTarget.reset();render();notice("Planned engineering change order created.");}catch(e){notice(e.message,true);}});
  $("change-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const data=formData(event.currentTarget);data.impact_analysis=[{area:data.area,impact:data.impact,required_action:data.required_action}];delete data.area;delete data.impact;delete data.required_action;product=await api("/api/tacto/products/"+product.product_id+"/change-requests",{method:"POST",body:JSON.stringify(data)});event.currentTarget.reset();render();notice("Engineering change request submitted.");}catch(e){notice(e.message,true);}});


  $("contact-form").addEventListener("submit",async(event)=>{event.preventDefault();try{await api("/api/tacto/contacts",{method:"POST",body:JSON.stringify(formData(event.currentTarget))});event.currentTarget.reset();await refreshSupplyChain();notice("Developer contact saved.");}catch(e){notice(e.message,true);}});
  $("supplier-link-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);d.quoted_unit_cost=d.quoted_unit_cost===""?null:Number(d.quoted_unit_cost);d.lead_time_days=d.lead_time_days===""?null:Number(d.lead_time_days);await api("/api/tacto/products/"+product.product_id+"/supply-chain/suppliers",{method:"POST",body:JSON.stringify(d)});event.currentTarget.reset();await refreshSupplyChain();notice("Supplier linked to BOM item.");}catch(e){notice(e.message,true);}});
  $("stock-movement-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);d.quantity=Number(d.quantity);await api("/api/tacto/products/"+product.product_id+"/supply-chain/movements",{method:"POST",body:JSON.stringify(d)});event.currentTarget.reset();$("stock-movement-form").elements.unit.value="each";$("stock-movement-form").elements.warehouse.value="Main";await refreshSupplyChain();notice("Stock movement posted to the ledger.");}catch(e){notice(e.message,true);}});
  $("quote-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);d.unit_price=Number(d.unit_price);d.minimum_order_quantity=Number(d.minimum_order_quantity);d.lead_time_days=d.lead_time_days===""?null:Number(d.lead_time_days);await api("/api/tacto/products/"+product.product_id+"/procurement/quotes",{method:"POST",body:JSON.stringify(d)});event.currentTarget.reset();await refreshSupplyChain();notice("Supplier quotation recorded.");}catch(e){notice(e.message,true);}});
  $("quote-compare-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);const result=await api("/api/tacto/products/"+product.product_id+"/procurement/quote-comparison/"+d.bom_item_id);list("quote-comparison-list",result.comparisons,(x)=>record(x.currency+" #"+x.currency_rank+" · "+x.supplier_company,x.unit_price+" "+x.currency+" / "+x.unit,"Lead time "+(x.lead_time_days==null?"n/a":x.lead_time_days+" days")+" · MOQ "+x.minimum_order_quantity));if(!result.comparisons.length)notice("No active supplier quotations for this BOM item.");}catch(e){notice(e.message,true);}});
  $("purchase-order-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);d.quote_ids=Array.from(event.currentTarget.elements.quote_ids.selectedOptions).map((x)=>x.value);await api("/api/tacto/products/"+product.product_id+"/procurement/purchase-orders",{method:"POST",body:JSON.stringify(d)});event.currentTarget.reset();await refreshSupplyChain();notice("Draft purchase order created.");}catch(e){notice(e.message,true);}});
  $("po-action-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);await api("/api/tacto/products/"+product.product_id+"/procurement/purchase-orders/"+d.purchase_order_id+"/action",{method:"POST",body:JSON.stringify({action:d.action})});await refreshSupplyChain();notice("Purchase order "+d.action+" action recorded.");}catch(e){notice(e.message,true);}});
  $("receipt-order-select").addEventListener("change",async()=>{try{const orders=await api("/api/tacto/products/"+product.product_id+"/procurement/purchase-orders");const order=orders.find((x)=>x.purchase_order_id===$("receipt-order-select").value);$("receipt-line-select").innerHTML=order?order.lines.filter((line)=>Number(line.quantity)>Number(line.received_quantity)).map((line)=>'<option value="'+esc(line.line_id)+'">'+esc(line.description+" · outstanding "+(Number(line.quantity)-Number(line.received_quantity))+" "+line.unit)+'</option>').join(""):"";}catch(e){notice(e.message,true);}});
  $("goods-receipt-form").addEventListener("submit",async(event)=>{event.preventDefault();try{const d=formData(event.currentTarget);const orderId=d.purchase_order_id;delete d.purchase_order_id;const lineId=d.line_id;const quantity=Number(d.quantity);delete d.line_id;delete d.quantity;d.lines=[{line_id:lineId,quantity}];await api("/api/tacto/products/"+product.product_id+"/procurement/purchase-orders/"+orderId+"/receipts",{method:"POST",body:JSON.stringify(d)});event.currentTarget.reset();await refreshSupplyChain();notice("Goods receipt posted; stock ledger updated.");}catch(e){notice(e.message,true);}});
  function lines(value) { return String(value||"").split("\n").map((x)=>x.trim()).filter(Boolean); }
  function submitRecord(formId, endpoint, transform, message) {
    $(formId).addEventListener("submit",async(event)=>{
      event.preventDefault();
      try {
        const data=transform(formData(event.currentTarget));
        product=await api("/api/tacto/products/"+product.product_id+"/"+endpoint,{method:"POST",body:JSON.stringify(data)});
        event.currentTarget.reset(); render(); notice(message);
      } catch(e) { notice(e.message,true); }
    });
  }
  submitRecord("verification-case-form","verification-cases",(d)=>{
    d.procedure_steps=lines(d.procedure_steps); d.acceptance_criteria=lines(d.acceptance_criteria); return d;
  },"Verification plan saved.");
  submitRecord("verification-run-form","verification-runs",(d)=>{
    d.plan_revision=product.verification_revisions.length?product.verification_revisions[product.verification_revisions.length-1].revision:0;
    d.evidence=d.evidence_label&&d.evidence_uri?[{label:d.evidence_label,uri:d.evidence_uri,evidence_type:"other"}]:[];
    delete d.evidence_label; delete d.evidence_uri; return d;
  },"Verification run recorded.");
  $("lifecycle-review-gate").addEventListener("change",()=>{const gate=product.lifecycle_gates.find((x)=>x.gate_id===$("lifecycle-review-gate").value);$("lifecycle-met-criteria").innerHTML=gate?gate.entry_criteria.concat(gate.exit_criteria).map((x)=>'<option value="'+esc(x.criterion_id)+'">'+esc(x.description)+'</option>').join(""):"";});
  submitRecord("lifecycle-gate-form","lifecycle-gates",(d)=>{
    d.entry_criteria=lines(d.entry_criteria).map((description)=>({description,required:true}));
    d.exit_criteria=lines(d.exit_criteria).map((description)=>({description,required:true})); return d;
  },"Lifecycle gate defined.");
  submitRecord("lifecycle-gate-review-form","lifecycle-gate-reviews",(d)=>d,"Lifecycle gate review recorded.");
  submitRecord("manufacturing-assessment-form","manufacturing-assessments",(d)=>d,"Manufacturing assessment saved.");
  submitRecord("manufacturing-operation-form","manufacturing-operations",(d)=>{d.sequence=Number(d.sequence);return d;},"Manufacturing operation saved.");
  submitRecord("work-instruction-form","work-instructions",(d)=>{d.revision=Number(d.revision);d.steps=lines(d.steps);return d;},"Work instruction saved.");
  submitRecord("tooling-form","tooling",(d)=>d,"Tooling record saved.");
  submitRecord("pilot-lot-form","pilot-lots",(d)=>{d.quantity=Number(d.quantity);d.product_revision=product.current_revision;d.bom_revision=product.current_bom_revision;return d;},"Pilot lot recorded.");
  submitRecord("readiness-review-form","production-readiness-reviews",(d)=>{
    const met=new Set(lines(d.met_criteria)); d.criteria=lines(d.criteria).map((description)=>({description,required:true,met:met.has(description)}));
    delete d.met_criteria; return d;
  },"Production-readiness review recorded.");

  loadProducts().catch((e)=>notice(e.message,true));
})();