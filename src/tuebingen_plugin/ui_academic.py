# ruff: noqa: E501 - embedded JavaScript retains readable source lines
from __future__ import annotations

ACADEMIC_PROGRESS_SCRIPT = r"""
  const compactNumber = value => {
    const number = Number(String(value).replace(",", "."));
    return Number.isFinite(number) ? String(number) : display(value);
  };

  function renderAcademicProgress(data) {
    const evidence = Array.isArray(data.evidence) ? data.evidence : [];
    const records = Array.isArray(data.records) ? data.records : [];
    const title = element("h1", "Academic progress");
    const intro = element("p", "Credits verified from explicit passed exam records.", "muted");
    const metric = element("div", undefined, "metric");
    metric.append(element("strong", `${compactNumber(data.verified_passed_credits ?? 0)} verified ECTS`));
    const summary = element("p", evidence.length
      ? `${evidence.length} passed ${evidence.length === 1 ? "record provides" : "records provide"} explicit evidence.`
      : "No exam record is explicitly marked as passed.", "summary");
    replace(title, intro, metric, summary);
    if (!records.length) return;
    app.append(element("h2", records.length === 1 ? "Exam record" : "Exam records"));
    const list = element("div", undefined, "records");
    records.forEach((record, index) => {
      const item = element("article", undefined, "record");
      if (index >= 3) item.hidden = true;
      item.append(element("div", record.title ?? "Exam record", "record-title"));
      const metadata = element("div", undefined, "metadata muted");
      if (record.cp !== null && record.cp !== undefined) metadata.append(element("span", `${compactNumber(record.cp)} ECTS`));
      if (record.grade) metadata.append(element("span", `Grade ${record.grade}`));
      if (record.status) metadata.append(element("span", `Status ${record.status}`));
      item.append(metadata);
      const passed = typeof record.status === "string" && ["be", "bestanden", "passed"].includes(record.status.trim().toLowerCase());
      if (!passed && record.status) item.append(element("p", `${record.status} is not explicit pass evidence, so these credits are not counted.`, "muted"));
      list.append(item);
    });
    app.append(list);
    if (records.length > 3) {
      const button = element("button", `Show ${records.length - 3} more`, "secondary");
      let expanded = false;
      button.onclick = () => {
        expanded = !expanded;
        Array.from(list.children).slice(3).forEach(item => { item.hidden = !expanded; });
        button.textContent = expanded ? "Show less" : `Show ${records.length - 3} more`;
      };
      app.append(button);
    }
  }
"""
