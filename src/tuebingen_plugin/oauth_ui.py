# ruff: noqa: E501 - embedded HTML and CSS retain readable source lines
from __future__ import annotations

from html import escape

from tuebingen_plugin.service_login import OAuthServiceConnector

_PRIVATE_OPT_IN = {"mail:read", "ppi:read"}
_SERVICE_COPY = {
    "alma:read": "Grades, exams, timetable, enrolments, and official reports.",
    "ilias:read": "Courses, tasks, deadlines, and selected learning content.",
    "moodle:read": "Courses, calendar items, grades, and notifications.",
    "mail:read": "Bounded plain-text mailbox reads. The session is memory-only.",
    "ppi:read": "Exam-protocol records and selected archives. Uses a separate password.",
}


def default_selected_scopes(
    connectors: tuple[OAuthServiceConnector, ...],
) -> list[str]:
    if len(connectors) == 1:
        return [connectors[0].scope]
    return [item.scope for item in connectors if item.scope not in _PRIVATE_OPT_IN]


def login_html(
    request_id: str,
    csrf: str,
    connectors: tuple[OAuthServiceConnector, ...],
    *,
    selected_scopes: list[str] | None = None,
    error: str | None = None,
) -> str:
    selected = set(selected_scopes or default_selected_scopes(connectors))
    groups = {item.credential_group for item in connectors}
    services = "".join(_service_option(item, item.scope in selected) for item in connectors)
    heading = (
        f"Connect {connectors[0].label}"
        if len(connectors) == 1
        else "Connect your study services"
    )
    university_fields = _university_fields(connectors) if "university" in groups else ""
    ppi_fields = _ppi_fields() if "ppi" in groups else ""
    alert = f'<div class="alert" role="alert">{escape(error)}</div>' if error else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Connect Uni Tuebingen StudyOS</title>
  <style>{_CSS}</style>
</head>
<body>
  <main class="shell">
    <header class="hero">
      <div class="mark" aria-hidden="true">S</div>
      <div><p class="eyebrow">UNOFFICIAL COMMUNITY CONNECTOR</p>
      <h1>{escape(heading)}</h1></div>
    </header>
    <p class="intro">Choose services first, then sign in directly with the corresponding
      account. Every connection is read-only and can be revoked independently.</p>
    {alert}
    <form method="post">
      <input type="hidden" name="request" value="{escape(request_id)}">
      <input type="hidden" name="csrf_token" value="{escape(csrf)}">
      <input type="hidden" name="scope_selection" value="1">
      <fieldset class="services">
        <legend>Choose services</legend>
        <p class="hint">Mail and PPI stay off until you explicitly select them.</p>
        <div class="service-grid">{services}</div>
      </fieldset>
      <div class="credentials">{university_fields}{ppi_fields}</div>
      <div class="privacy">
        <strong>Credentials stay out of the conversation.</strong>
        <span>Your password is used only to create the selected sessions and is
        discarded immediately. No separate plugin account is created.</span>
      </div>
      <button type="submit">Connect selected services</button>
    </form>
    <footer>Uni Tuebingen StudyOS · Unofficial · Read-only</footer>
  </main>
</body>
</html>"""


def message_html(message: str, *, title: str = "Unable to connect") -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{_CSS}</style></head>
<body><main class="shell compact"><div class="mark" aria-hidden="true">S</div>
<p class="eyebrow">UNOFFICIAL COMMUNITY CONNECTOR</p>
<h1>{escape(title)}</h1><div class="alert" role="alert">{escape(message)}</div>
<p class="hint">Close this page and retry the connection from your assistant.</p>
</main></body></html>"""


def _service_option(connector: OAuthServiceConnector, checked: bool) -> str:
    checked_attr = " checked" if checked else ""
    description = _SERVICE_COPY.get(connector.scope, "Read-only service access.")
    return (
        '<label class="service-option">'
        f'<input type="checkbox" name="scope" value="{escape(connector.scope)}"'
        f"{checked_attr}>"
        '<span class="check" aria-hidden="true">✓</span><span class="service-copy">'
        f"<strong>{escape(connector.label)}</strong><small>{escape(description)}</small>"
        "</span></label>"
    )


def _university_fields(connectors: tuple[OAuthServiceConnector, ...]) -> str:
    labels = ", ".join(
        item.label for item in connectors if item.credential_group == "university"
    )
    return f"""<fieldset class="credential-card university">
<legend>University account</legend>
<p class="hint">Used only for selected {escape(labels)} services.</p>
<label for="username">University username</label>
<input id="username" name="username" autocomplete="username" spellcheck="false">
<label for="password">University password</label>
<input id="password" name="password" type="password" autocomplete="current-password"
  aria-describedby="university-password-note">
<small id="university-password-note">Submitted directly over this encrypted connection.</small>
</fieldset>"""


def _ppi_fields() -> str:
    return """<fieldset class="credential-card ppi">
<legend>PPI account</legend>
<p class="hint">Only needed when PPI is selected. It uses a separate password.</p>
<label for="ppi_username">PPI username</label>
<input id="ppi_username" name="ppi_username" autocomplete="username" spellcheck="false">
<label for="ppi_password">Separate PPI password</label>
<input id="ppi_password" name="ppi_password" type="password"
  autocomplete="current-password" aria-describedby="ppi-password-note">
<small id="ppi-password-note">Use the password configured separately for PPI.</small>
</fieldset>"""


_CSS = """
:root{color-scheme:light;font:16px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,sans-serif;
  --ink:#10242a;--muted:#587078;--brand:#0f6f78;--brand-dark:#0b5058;--line:#dce7e8;
  --wash:#f1f8f8;--danger:#9f2d35}*{box-sizing:border-box}body{margin:0;min-height:100vh;
  color:var(--ink);background:radial-gradient(circle at 50% 0,#dff2f1 0,transparent 38rem),#f5f8f8}
.shell{width:min(46rem,calc(100% - 2rem));margin:clamp(1rem,6vh,4rem) auto;padding:clamp(1.25rem,4vw,2.25rem);
  background:#fff;border-radius:1.5rem;box-shadow:0 1px 2px #10242a0d,0 18px 50px #173f4614}
.shell.compact{max-width:32rem}.hero{display:flex;align-items:center;gap:1rem}.mark{display:grid;place-items:center;
  width:3rem;height:3rem;flex:0 0 auto;border-radius:1rem;color:#fff;background:var(--brand);
  font-size:1.25rem;font-weight:750;box-shadow:inset 0 0 0 1px #fff3,0 7px 18px #0f6f7830}
h1{margin:.1rem 0;font-size:clamp(1.55rem,4vw,2rem);line-height:1.15;letter-spacing:-.025em}
.eyebrow{margin:0;color:var(--brand);font-size:.72rem;font-weight:750;letter-spacing:.11em}
.intro{margin:1.25rem 0 1.5rem;color:var(--muted)}fieldset{min-width:0;margin:0;padding:0;border:0}
legend{padding:0;font-size:1rem;font-weight:750}.hint{margin:.3rem 0 .85rem;color:var(--muted);font-size:.875rem}
.service-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.65rem}
.service-option{position:relative;display:flex;gap:.75rem;min-height:5.3rem;padding:.9rem;border:1px solid var(--line);
  border-radius:1rem;background:#fff;cursor:pointer;transition-property:border-color,background-color,box-shadow;
  transition-duration:140ms}.service-option:hover{border-color:#a8c9cb;background:#fbfefe}
.service-option:has(input:checked){border-color:#71afb3;background:var(--wash);box-shadow:inset 0 0 0 1px #71afb340}
.service-option input{position:absolute;opacity:0;pointer-events:none}.check{display:grid;place-items:center;width:1.35rem;
  height:1.35rem;flex:0 0 auto;margin-top:.05rem;border:1px solid #a8babc;border-radius:.42rem;color:transparent;
  background:#fff;font-size:.75rem;font-weight:800}.service-option:has(input:checked) .check{border-color:var(--brand);
  color:#fff;background:var(--brand)}.service-option:has(input:focus-visible){outline:3px solid #167f8b55;outline-offset:2px}
.service-copy{display:grid;align-content:start;gap:.15rem}.service-copy strong{font-size:.94rem}.service-copy small{
  color:var(--muted);line-height:1.35}.credentials{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem;
  margin-top:1.3rem}.credential-card{padding:1rem;border:1px solid var(--line);border-radius:1rem}
form:not(:has(input[value="ppi:read"]:checked)) .credential-card.ppi{display:none}
form:not(:has(input[value="alma:read"]:checked,input[value="ilias:read"]:checked,input[value="moodle:read"]:checked,
  input[value="mail:read"]:checked)) .credential-card.university{display:none}
label:not(.service-option){display:block;margin:.75rem 0 .3rem;font-size:.86rem;font-weight:650}
input:not([type=checkbox]){width:100%;min-height:2.8rem;padding:.65rem .75rem;border:1px solid #b9cacc;
  border-radius:.72rem;background:#fff;color:var(--ink);font:inherit}input:not([type=checkbox]):focus-visible,
button:focus-visible{outline:3px solid #167f8b55;outline-offset:2px;border-color:var(--brand)}
.credential-card small{display:block;margin-top:.35rem;color:var(--muted);font-size:.75rem}.privacy{display:grid;gap:.15rem;
  margin:1rem 0;padding:.9rem 1rem;border-radius:.85rem;background:#f5f8f8;color:var(--muted);font-size:.82rem}
.privacy strong{color:var(--ink)}button{width:100%;min-height:3rem;padding:.75rem 1rem;border:0;border-radius:.8rem;
  color:#fff;background:var(--brand);font:inherit;font-weight:750;cursor:pointer;box-shadow:0 6px 16px #0f6f7829;
  transition-property:background-color,transform;transition-duration:120ms}button:hover{background:var(--brand-dark)}
button:active{transform:scale(.96)}.alert{margin:1rem 0;padding:.8rem 1rem;border-left:4px solid var(--danger);
  border-radius:.5rem;background:#fff3f3;color:#7e2229}footer{margin-top:1rem;color:#7a8d92;font-size:.75rem;text-align:center}
@media(max-width:42rem){.service-grid,.credentials{grid-template-columns:1fr}.shell{width:min(100% - 1rem,46rem);
  margin:.5rem auto;border-radius:1.15rem}.hero{align-items:flex-start}}
@media(prefers-reduced-motion:reduce){.service-option,button{transition:none}}
@media(forced-colors:active){.service-option:has(input:checked),.check,button{forced-color-adjust:auto}}
"""
