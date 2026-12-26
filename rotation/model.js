const stages = {
  "Site support requested":"Compatibility", "No matching login":"Site matching",
  "Cannot sign in":"Sign-in", "Cannot find password settings":"Settings",
  "Autofill unavailable":"Fill", "Generator unavailable":"Generation",
  "Password update failed":"Password change", "Verification failed":"Verification",
  "SSO or passwordless":"Authentication", "Other incompatibility":"Other"
};
export const reasons = Object.keys(stages);

export function adobeRoute(url, rule, task) {
  const page = new URL(url);
  if (page.protocol !== "https:" || !page.hostname.endsWith(".adobe.com")) return "away";
  if (!task.opened && !task.phase) return "sign-in";
  return rule.identityHosts.includes(page.hostname) && task.user && task.phase ? "change" : "away";
}

export function destination(site, rule) {
  return rule.settingsUrl || site.url;
}

export function makeDirectory(catalogue) {
  const byHost = new Map();
  for (const [name, rule] of Object.entries(catalogue)) {
    for (const address of [rule.settingsUrl,rule.signInUrl].filter(Boolean)) {
      const target = new URL(address);
      if (target.protocol !== "https:" || !(target.host===name || target.host.endsWith("."+name)) || target.username || target.password)
        throw Error("Invalid catalogue target");
    }
    byHost.set(name, {...rule, name});
  }
  return (host,domain) => byHost.get(host) || byHost.get(domain) || {name:host,status:"Unknown"};
}

export function webHost(value) {
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password ? url.host : "";
  } catch { return ""; }
}

export function matchingSite(item, host) {
  if (!host) return undefined;
  return item.sites.find(s=>webHost(s.url)===host) ||
    item.sites.find(s=>{
      if (!s.subdomains || !s.domain) return false;
      const port=new URL(s.url).port;
      const base=s.domain+(port ? ":"+port : "");
      return host===base || host.endsWith("."+base);
    });
}

export function related(a,b) {
  return a.sites.some(s=>b.sites.some(t=>webHost(s.url)===webHost(t.url) ||
    (s.domain && s.domain===t.domain)));
}

export function publicDomain(value) {
  return typeof value==="string" && value.length<=253 &&
    /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/.test(value);
}

export function draft(domain, reason, version) {
  if ((domain!=="" && !publicDomain(domain)) || !reasons.includes(reason) ||
      !/^\d+(?:\.\d+){2}$/.test(version)) throw Error("Invalid report");
  const stage = stages[reason];
  return {
    title: reason + (domain ? " - "+domain : ""),
    body: ["Site: "+(domain || "Withheld"), "Stage: "+stage, "Problem: "+reason,
      "Password Rotation Assistant "+version].join("\n")
  };
}

export function issue(domain, reason, version) {
  return "https://github.com/corrin/password-rotation-assistant/issues/new?" +
    new URLSearchParams(draft(domain, reason, version));
}

export function order(items, mode, host="") {
  const matches = new Set(items.filter(i=>matchingSite(i,host)));
  return items.filter(i=>!i.archived || matches.has(i)).sort((a,b) => {
    const priority = Number(matches.has(b)) - Number(matches.has(a));
    if (priority) return priority;
    const delta = Date.parse(a.modified) - Date.parse(b.modified);
    return (mode === "name" ? 0 : mode === "old" ? delta : -delta) ||
      a.title.localeCompare(b.title) || a.key.localeCompare(b.key);
  });
}

// Chrome serializes this function into the isolated world of the selected tab.
export function assistChange(mayOpen, site, token, change, signals) {
  const reddit=site==="reddit.com";
  if (reddit ? location.origin!=="https://www.reddit.com" || !/^\/settings\/?$/.test(location.pathname)
             : site==="github.com" ? location.origin!=="https://github.com" || !/^\/settings\/security\/?$/.test(location.pathname)
             : site!=="adobe.com" || location.origin!=="https://account.adobe.com" || !/^\/security\/?$/.test(location.pathname))
    return "away";
  const roots=[document];
  for (const root of roots)
    for (const el of root.querySelectorAll("*")) if (el.shadowRoot) roots.push(el.shadowRoot);
  const all=selector=>roots.flatMap(root=>[...root.querySelectorAll(selector)]);
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility==="visible";
  const notices = all('[role=alert],[role=status],[aria-live=polite],[aria-live=assertive],h1,h2,h3').filter(visible);
  const messages = notices.map(el=>el.textContent.trim());
  if (messages.some(t=>/incorrect (?:current )?password|password is incorrect/i.test(t))) return "incorrect_password";
  if (messages.some(t=>/password (?:change failed|was not changed)|could(?:n.t| not) (?:change|update) (?:your )?password/i.test(t))) return "rejected";
  if (all("input[type=password][aria-invalid=true]").some(visible) ||
      messages.some(t=>/error|failed|unable to|try again|too many|denied|does not match|invalid|something went wrong/i.test(t))) return "error";
  if (signals && messages.some(t=>new RegExp(signals.changed,"i").test(t))) return reddit && !(globalThis.changeToken===token && globalThis.changeSubmitted) ? "unknown" : "success";
  if (notices.some(el=>el.getAttribute("role")==="alert" && el.textContent.trim())) return "alert";
  const fields = all('input[type=password]').filter(visible);
  if (reddit && (fields.length || all("#password-rpl-modal-card").some(visible))) {
    if (globalThis.changeToken===token && globalThis.changeSubmitted) return "submitted";
    const inside=(node,id)=>{
      for (;node;node=node.parentElement || node.getRootNode().host) if (node.id===id) return true;
      return false;
    };
    const inputs=["current","new","verify"].map(part=>
      fields.filter(f=>inside(f,"settings-password-modal-"+part+"-password") && inside(f,"password-rpl-modal-card")));
    const saves=all("button").filter(b=>visible(b) && inside(b,"password-rpl-modal-card") && b.textContent.trim()==="Save");
    if (inputs.some(group=>group.length!==1) || saves.length!==1 || new Set(inputs.flat()).size!==3) return "unknown";
    const users=new Set();
    for (const app of all("shreddit-app[username]")) users.add(app.getAttribute("username").toLowerCase());
    for (const link of all('header a[href], #user-drawer a[href], reddit-header-action-items a[href]')) {
      const name=new URL(link.href).pathname.match(/^\/user\/([\w-]+)\/?$/i);
      if (name && new URL(link.href).origin===location.origin) users.add(name[1].toLowerCase());
    }
    for (const link of all('a[href*="/user/"][href*="/communities"]')) {
      const name=link.pathname.match(/^\/user\/([\w-]+)\/communities\/?$/i);
      if (name && link.origin===location.origin && link.textContent.trim()==="Manage Communities")
        users.add(name[1].toLowerCase());
    }
    const [user]=users;
    if (!user || users.size!==1) return "identity";
    if (!change) return {user};
    if (change.user!==user || !change.current || !change.replacement) return "identity";
    const values=[change.current,change.replacement,change.replacement];
    const nodes=inputs.flat();
    if (nodes.some(f=>f.disabled || f.readOnly)) return "unknown";
    nodes.forEach((field,index)=>{
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(field,values[index]);
      field.dispatchEvent(new Event("input",{bubbles:true,composed:true}));
      field.dispatchEvent(new Event("change",{bubbles:true,composed:true}));
    });
    const [save]=saves;
    return (async()=>{
      for (let n=0;n<40;n++) {
        await new Promise(resolve=>setTimeout(resolve,100));
        if (!visible(save) || nodes.some((f,i)=>!visible(f) || f.value!==values[i] || !f.validity.valid) ||
            location.origin!=="https://www.reddit.com" || !/^\/settings\/?$/.test(location.pathname) ||
            document.hidden || all('[role=alert],[aria-invalid=true]').some(visible)) return "error";
        if (!save.disabled && save.getAttribute("aria-disabled")!=="true") {
          globalThis.changeToken=token;
          globalThis.changeSubmitted=true;
          save.click();
          return "submitted";
        }
      }
      return "error";
    })();
  }
  if (fields.length) return fields.length>1 || fields[0].autocomplete==="new-password" ? "new" : "current";
  if (site==="github.com") return "manual";
  if (!mayOpen || all('dialog,[role=dialog]').some(visible)) return "waiting";
  const buttons = all('button').filter(b=>{
    if (!visible(b) || b.disabled || b.form || b.closest("form") || b.getAttribute("aria-disabled")==="true") return false;
    if (reddit) return /^Open modal to change setting: Password$/i.test((b.getAttribute("aria-label") || b.textContent).trim());
    if (/^change password$/i.test(b.getAttribute("aria-label") || b.textContent.trim())) return true;
    if (!/^change$/i.test(b.textContent.trim())) return false;
    if (b.closest('[data-testid="password"]') || b.matches('[data-testid="password"]')) return true;
    const section = b.closest("section,article,[role=region],li");
    if (!section || section.querySelectorAll("button").length!==1) return false;
    const headings = section.querySelectorAll("h1,h2,h3,h4,[role=heading]");
    return headings.length===1 && /^password$/i.test(headings[0].textContent.trim());
  });
  if (buttons.length!==1) return reddit ? (buttons.length ? "unknown" : "waiting") : "manual";
  if (site==="adobe.com") {
    const labels=all('account-menu-trigger,header [aria-label],[data-testid="account-email"],[data-testid="email"]')
      .filter(visible).map(el=>[el.getAttribute("aria-label"),el.innerText].join(" "));
    const users=new Set(labels.flatMap(text=>text.toLowerCase().match(/[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}/g) || []));
    if (users.size!==1) return "identity";
    buttons[0].click();
    return {opened:true,user:[...users][0]};
  }
  buttons[0].click();
  return "opened";
}

// The isolated script reports events only. No form values or page text leave the tab.
export function signInSignal(token, user, signals) {
  const roots=[document];
  for (const root of roots)
    for (const el of root.querySelectorAll("*")) if (el.shadowRoot) roots.push(el.shadowRoot);
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility==="visible";
  const shown = selector => roots.flatMap(root=>[...root.querySelectorAll(selector)]).filter(visible);
  if (shown('[role=alert],[aria-invalid=true]').length) return "warning";
  const passwords = shown('input[type=password]');
  if (!passwords.length && shown('input').some(el=>{
    const type=(el.type || "text").toLowerCase();
    if (!["text","tel","number",""].includes(type) || el.disabled || el.readOnly) return false;
    if (/one-time-code|one-time-password/i.test(el.autocomplete || "")) return true;
    return /verification[\s_-]*code|security[\s_-]*code|one[\s_-]*time[\s_-]*(?:code|password)|\botp\b/i.test(
      [el.id,el.name,el.getAttribute("aria-label"),el.placeholder].filter(Boolean).join(" "));
  })) return "challenge";
  if (passwords.length===1 && passwords[0].autocomplete!=="new-password") {
    const form=passwords[0].form;
    let control=form?.method==="post" ? form : null;
    if (!control && location.origin==="https://www.reddit.com") {
      const container=el=>{
        for (;el;el=el.parentElement || el.getRootNode().host)
          if (el.matches("faceplate-form")) return el;
      };
      const group=container(passwords[0]);
      const buttons=shown('button[type=button]').filter(b=>group && container(b)===group &&
        /^log in$/i.test((b.getAttribute("aria-label") || b.textContent).trim()));
      if (buttons.length===1) control=buttons[0];
    }
    if (!control && ["https://account.adobe.com","https://auth.services.adobe.com"].includes(location.origin)) {
      const buttons=shown('button,[role=button],input[type=submit]').filter(b=>
        (!form || b.form===form || form.contains(b)) &&
        /^continue$/i.test((b.getAttribute("aria-label") || b.textContent || b.value || "").trim()));
      if (buttons.length===1) control=buttons[0];
    }
    if (control && (globalThis.rotationAttempt!==token || globalThis.rotationControl!==control)) {
      globalThis.rotationAttempt=token;
      globalThis.rotationControl=control;
      const event=control===form ? "submit" : "click";
      const sent=e=>{
        if (e.isTrusted && visible(passwords[0]) && globalThis.rotationAttempt===token && globalThis.rotationControl===control)
          chrome.runtime.sendMessage({submitted:token}).catch(()=>{});
      };
      control.addEventListener(event,sent,{once:true,capture:true});
      setTimeout(()=>control.removeEventListener(event,sent,true),180000);
    }
    return "password";
  }
  if (passwords.length) return "unknown";
  if (user) {
    if (location.origin==="https://account.adobe.com") {
      const labels=shown('account-menu-trigger,header [aria-label],[data-testid="account-email"],[data-testid="email"]')
        .map(el=>[el.getAttribute("aria-label"),el.innerText].join(" "));
      const users=new Set(labels.flatMap(text=>text.toLowerCase().match(/[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}/g) || []));
      return users.size===1 && users.has(user.toLowerCase()) ? "authenticated" : "unknown";
    }
    return roots.some(root=>[...root.querySelectorAll("shreddit-app[username]")].some(app=>app.getAttribute("username").toLowerCase()===user) ||
      [...root.querySelectorAll('header a[href], a[href*="/user/"][href*="/communities"]')].some(a=>a.origin===location.origin && (a.pathname.toLowerCase().replace(/\/$/,"")==="/user/"+user || (a.textContent.trim()==="Manage Communities" && a.pathname.toLowerCase().replace(/\/$/,"")==="/user/"+user+"/communities")))) ? "authenticated" : "unknown";
  }
  if (signals && shown('button,a,[role=menuitem]').some(el=>new RegExp(signals.signedOut,"i").test((el.getAttribute("aria-label")||el.textContent).trim())))
    return "authenticated";
  return "unknown";
}

// Runs in the isolated world of the selected Adobe document. The two screens
// share PasswordChange-PasswordField, including during client-side navigation.
export async function adobeStep(phase, value) {
  if (location.origin !== "https://auth.services.adobe.com" || document.hidden) return "away";
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
  const shown = selector => [...document.querySelectorAll(selector)].filter(visible);
  if (shown('[role=alert],[aria-invalid=true]').some(el=>el.textContent.trim() || el.matches('[aria-invalid=true]')))
    return "error";
  const fields = shown('input[type=password]');
  if (!fields.length) return "waiting";
  const first = fields.find(el=>el.id==="PasswordChange-PasswordField");
  const repeat = fields.find(el=>el.id==="PasswordChange-PasswordRepeatField");
  if (!first || fields.length!==(repeat ? 2 : 1)) return "unknown";
  const screen = repeat ? "new" : "current";
  if (screen!==phase) return "waiting";
  const label = repeat ? "Update Password" : "Continue";
  const buttons = shown('button,[role=button],input[type=submit]').filter(el=>
    (el.getAttribute("aria-label") || el.innerText || el.value || "").trim()===label);
  if (buttons.length!==1 || fields.some(el=>el.disabled || el.readOnly)) return "waiting";
  if (!value) return screen;
  const button=buttons[0];
  const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set;
  for (const field of fields) {
    set.call(field,value);
    for (const type of ["input","change"]) field.dispatchEvent(new Event(type,{bubbles:true,composed:true}));
  }
  for (let n=0;n<40;n++) {
    await new Promise(resolve=>setTimeout(resolve,100));
    if (document.hidden || !visible(button) || fields.some(el=>!visible(el) || el.value!==value || !el.validity.valid)
        || shown('[aria-invalid=true],[role=alert]').some(el=>el.textContent.trim() || el.matches('[aria-invalid=true]'))) return "error";
    if (!button.disabled && button.getAttribute("aria-disabled")!=="true") {
      button.click();
      return "submitted";
    }
  }
  return "error";
}
