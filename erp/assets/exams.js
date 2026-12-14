(() => {
  const el = id => document.getElementById(id);
  const read = id => JSON.parse(el(id).textContent);
  const list = el("part-list"), tags = read("exam-tags"), levels = read("exam-levels");
  function sum() {
    const total = [...list.querySelectorAll(".part-value")].reduce((s,i) => s + Number(i.value), 0);
    el("part-sum").textContent = total.toLocaleString("vi-VN", {maximumFractionDigits:5}) +
      " / " + (el("id_total").value || "…") + " điểm";
    el("add-part").disabled = list.children.length >= 40;
  }
  function append(part = {}) {
    const box = document.createElement("div");
    box.className = "exam-part";
    box.innerHTML = `<label>Tên bài hoặc nhóm<input class="part-name" required maxlength="100" placeholder="Bài 1 · Nhóm cơ bản"></label>
      <label>Điểm<input class="part-value" required type="number" step=".00001" min=".00001"></label>
      <label>Độ khó OJ<select required><option value="">Chọn mức</option></select></label>
      <button type="button">Xóa phần</button><details><summary></summary><div class="exam-tags"></div></details>`;
    box.querySelector(".part-name").value = part.name || "";
    box.querySelector(".part-value").value = part.points || "";
    const select = box.querySelector("select");
    for (const n of levels) select.add(new Option(n,n,false,n===part.difficulty));
    const pick = box.querySelector(".exam-tags");
    function update() {
      const codes = [...pick.querySelectorAll(":checked")].map(i => i.value);
      box.querySelector("summary").textContent = codes.length ? codes.map(c=>tags[c]).join(", ") : "Chọn kiến thức liên quan";
    }
    for (const [code,name] of Object.entries(tags)) {
      const label = document.createElement("label"), input = document.createElement("input");
      input.type = "checkbox"; input.value = code; input.checked = (part.tags || []).includes(code);
      label.append(input, code + " · " + name); pick.append(label);
    }
    pick.onchange = update; update();
    box.querySelector("button").onclick = () => { box.remove(); sum(); };
    list.append(box); sum();
  }
  read("initial-parts").forEach(append);
  if (!list.children.length) append();
  el("add-part").onclick = () => append();
  list.addEventListener("input",sum); el("id_total").oninput = sum;
  el("exam-editor").onsubmit = () => {
    el("parts-json").value = JSON.stringify([...list.children].map(box => ({
      name:box.querySelector(".part-name").value, points:box.querySelector(".part-value").value,
      difficulty:Number(box.querySelector("select").value),
      tags:[...box.querySelectorAll("input[type=checkbox]:checked")].map(i=>i.value)
    })));
  };
  document.querySelectorAll("[data-score]").forEach(btn => btn.onclick = () => {
    const row = read("exam-scores")[btn.dataset.score];
    el("id_title").value = row.name;
    el("id_route").value = row.route + (row.nv ? " · NV" + row.nv : "");
    el("id_cutoff").value = row.cutoff; el("id_benchmark").value = row.url;
    el("id_weight").value = row.formula?.match(/(\d+) ×/)?.[1] || "";
    el("id_rules").value = [row.year,row.formula,row.note].filter(Boolean).join(" · ");
    el("id_confirm").checked = false;
    el("id_weight").focus();
  });
  const online = document.querySelector("#online form");
  function filterSchools() {
    const school = online.elements.school;
    school.value = "";
    school.disabled = online.elements.kind.selectedIndex !== 0;
    for (const option of school.options) option.hidden = !!option.value && option.dataset.place !== online.elements.place.value;
  }
  online.elements.place.onchange = online.elements.kind.onchange = filterSchools;
  filterSchools();
  el("direct-search").onclick = () => {
    if (!online.reportValidity()) return;
    const fields = online.elements;
    const school = fields.school.value ? fields.school.selectedOptions[0].text : "";
    const query = ["Tin học",fields.kind.value,fields.place.value,school,fields.year.value,"đề thi cấu trúc điểm"].join(" ");
    window.open("https://www.google.com/search?q=" + encodeURIComponent(query),"_blank","noopener,noreferrer");
  };
  el("use-summary")?.addEventListener("click", () => {
    const field = document.querySelector("textarea[name=extract]");
    field.closest("details").open = true;
    field.value = el("web-summary").innerText;
    field.focus();
  });
  document.querySelectorAll("[data-confirm]").forEach(b=>b.onclick=()=>confirm(b.dataset.confirm));
  document.querySelectorAll("form[method=post]").forEach(form => form.addEventListener("submit",e=>{
    if (["ai","analyze","draft","search"].includes(e.submitter?.value)) {
      e.submitter.textContent = "Đang phân tích…";
      form.style.pointerEvents = "none";
    }
  }));
})();
