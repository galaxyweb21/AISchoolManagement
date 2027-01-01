(function () {
  "use strict";
  if (window.__eduaiVoiceAssistantLoaded) return;
  window.__eduaiVoiceAssistantLoaded = true;

  var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  var language = "en-US";
  var recognition = null;
  var listening = false;
  var manuallyStopped = false;
  var wakeArmed = false;
  var restartTimer = null;
  var mode = sessionStorage.getItem("eduaiVoiceMode") || "continuous";
  var engine = sessionStorage.getItem("eduaiVoiceEngine") || "offline";
  var wakePhrase = /\b(?:hey|hi|hello)\s+edu\s*ai\b/i;
  var voiceSequenceMode = false;

  function norm(s) {
    return String(s || "").toLowerCase().replace(/[’']/g, "")
      .replace(/[^a-z0-9\s/-]/g, " ").replace(/\s+/g, " ").trim();
  }
  function setStatus(s) {
    var el = document.getElementById("eduai-voice-status");
    if (el) el.textContent = s;
  }
  function showTranscript(s) {
    var el = document.getElementById("eduai-voice-transcript");
    if (el) el.textContent = s || "Your spoken command will appear here.";
  }
  function speak(s) {
    if (!window.speechSynthesis || !s) return;
    if (!voiceSequenceMode) window.speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(s); u.lang = language;
    window.speechSynthesis.speak(u);
  }
  function matchText(s) {
    return norm(s).replace(/\bstudents\b/g, "student")
      .replace(/\bteachers\b/g, "teacher").replace(/\bfees\b/g, "fee")
      .replace(/\bexaminations\b/g, "exam").replace(/\bexams\b/g, "exam")
      .replace(/\bresults\b/g, "result").replace(/\bparents\b/g, "parent")
      .replace(/\bclasses\b/g, "class").replace(/\bpayments\b/g, "payment")
      .replace(/\binvoices\b/g, "invoice").replace(/\breports\b/g, "report")
      .replace(/\bsettings\b/g, "setting").replace(/\bannouncements\b/g, "announcement");
  }
  // Spoken synonyms are matched only against links already rendered for the signed-in user.
  // This avoids inventing URLs and keeps Django's existing navigation permissions authoritative.
  var routeAliases = {
    "dashboard": ["dashboard", "home", "overview"],
    "student": ["student", "pupil", "learner", "enrollment", "enrolment"],
    "teacher": ["teacher", "educator", "faculty"],
    "staff": ["staff", "employee", "employees", "human resource", "hr"],
    "parent": ["parent", "guardian"],
    "attendance": ["attendance", "roll call", "check in", "check-in", "absent", "presence"],
    "class": ["class", "classroom", "grade", "grade level", "section"],
    "timetable": ["timetable", "schedule", "lesson plan", "period"],
    "subject": ["subject", "course", "curriculum"],
    "exam": ["exam", "examination", "assessment", "test", "quiz"],
    "result": ["result", "report card", "grade book", "marks", "scores"],
    "fee": ["fee", "fees", "school fee", "tuition", "billing"],
    "finance": ["finance", "financial", "accounting", "accounts", "payment", "invoice", "expense"],
    "payroll": ["payroll", "salary", "salaries", "payslip"],
    "library": ["library", "books", "book", "lending"],
    "transport": ["transport", "bus", "vehicle", "route"],
    "communication": ["communication", "message", "messages", "inbox", "sms", "email"],
    "announcement": ["announcement", "notice", "news"],
    "report": ["report", "analytics", "statistics", "performance"],
    "setting": ["setting", "configuration", "preferences"],
    "admission": ["admission", "admissions", "applicant", "application"],
    "discipline": ["discipline", "incident", "behaviour", "behavior"],
    "event": ["event", "calendar", "holiday"]
  };
  function navigationLinks() {
    return Array.prototype.slice.call(document.querySelectorAll("a[href]")).filter(function (a) {
      var h = a.getAttribute("href") || "";
      return h && h.charAt(0) !== "#" && !/^(javascript:|mailto:|tel:)/i.test(h) &&
        a.origin === location.origin && a.getAttribute("aria-disabled") !== "true" &&
        !a.hasAttribute("download") && isVisible(a) &&
        !a.closest("[hidden],[aria-hidden='true']");
    });
  }
  function labelOf(a) {
    return norm(a.innerText || a.textContent || a.getAttribute("aria-label") || a.title);
  }
  function navigate(target) {
    var wanted = matchText(target);
    if (!wanted) return false;
    var aliases = routeAliases[wanted] || [wanted];
    var found = [];
    navigationLinks().forEach(function (a) {
      var label = matchText(labelOf(a));
      var path = matchText((a.pathname || "") + " " + (a.getAttribute("href") || "").replace(/[\/_-]+/g, " "));
      var title = matchText(a.getAttribute("title") || a.getAttribute("aria-label") || "");
      var score = 0;
      aliases.forEach(function (alias) {
        var term = matchText(alias);
        if (!term) return;
        if (label === term || title === term) score = Math.max(score, 120);
        else if (label.indexOf(term) >= 0 || title.indexOf(term) >= 0) score = Math.max(score, 95);
        else if (path.split(/\s+/).indexOf(term) >= 0 || path.indexOf("/" + term.replace(/\s+/g, "-") + "/") >= 0) score = Math.max(score, 78);
        else if (term.length > 3 && path.indexOf(term) >= 0) score = Math.max(score, 65);
      });
      if (score) found.push({a:a, score:score});
    });
    found.sort(function (x,y){ return y.score-x.score; });
    if (!found.length) {
      setStatus("I could not find that page in the navigation currently available to your account. Try a shorter module name, or say ‘help’.");
      speak("I could not find that page in your available navigation."); return false;
    }
    var top = found[0], ties = found.filter(function(x){return x.score===top.score;});
    if (ties.length > 1) {
      setStatus("I found more than one matching page. Please say a more specific name, such as ‘student list’ or ‘student admissions’.");
      speak("Several pages match. Please be more specific."); return false;
    }
    setStatus("Opening " + (top.a.innerText.trim() || top.a.getAttribute("aria-label") || "page") + ".");
    location.assign(top.a.href); return true;
  }

  function isVisible(el) {
    return !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length) && !el.disabled);
  }
  function controlLabel(el) {
    var parts=[el.name,el.id,el.getAttribute('placeholder'),el.getAttribute('aria-label'),el.title];
    if(el.id){var lab=document.querySelector('label[for="'+CSS.escape(el.id)+'"]');if(lab)parts.push(lab.textContent);}
    if(el.closest('.input-group'))parts.push(el.closest('.input-group').innerText);
    return norm(parts.join(' '));
  }
  function submitControl(el) {
    var form=el && el.closest('form');
    if(!form){setStatus('I updated the control, but could not find a form to apply it.');return false;}
    if(typeof form.requestSubmit==='function') form.requestSubmit(); else form.submit();
    return true;
  }
  function searchPage(term) {
    term=String(term||'').trim();
    if(!term){setStatus('Please say what you want to search for.');return false;}
    var candidates=Array.prototype.slice.call(document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea'))
      .filter(isVisible).filter(function(el){
        return !el.disabled && !el.readOnly && !el.closest("[hidden],[aria-hidden='true']") &&
          /search|query|keyword|filter|student|staff|teacher|parent|name|admission|reference/.test(controlLabel(el));
      });
    candidates.sort(function(a,b){
      function score(el){var l=controlLabel(el),v=0;if(el.type==='search')v+=50;if(/search|query|keyword/.test(l))v+=35;if(el.name==='q'||el.name==='search')v+=30;if(/sidebar|menu/.test(l))v-=100;return v;}
      return score(b)-score(a);
    });
    if(!candidates.length){setStatus('I could not find a search field on this page. Open the relevant list page and try again.');speak('I could not find a search field on this page.');return false;}
    var input=candidates[0];input.focus();input.value=term;input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));
    var form=input.closest('form');
    if(form && (form.method||'get').toLowerCase()==='get') { submitControl(input); }
    else {
      setStatus('Search text entered. Review it and press the page Search button to apply it.');
      speak('Search text entered. Press the page search button to apply it.');
    }
    return true;
  }
  // Entity search is deliberately limited to the relevant list page. It never opens a record.
  function searchEntity(type, name) {
    name=String(name||'').trim();
    if(!name || name.length<2) {
      var ask='Please say the full name you want to find.';
      setStatus(ask); speak(ask); return false;
    }
    var context=norm(currentPageTitle()+' '+location.pathname);
    var aliases={student:/student|learner|pupil/,staff:/staff|employee|human resource/,teacher:/teacher|educator|faculty/,parent:/parent|guardian/};
    if(!aliases[type] || !aliases[type].test(context)) {
      var guidance='Please open the '+type+' list first. I will search only within the relevant list and will not open a record automatically.';
      setStatus(guidance); speak(guidance);
      navigate(type); return false;
    }
    var candidates=Array.prototype.slice.call(document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea'))
      .filter(isVisible).filter(function(el){
        if(el.disabled || el.readOnly || el.closest('[hidden],[aria-hidden="true"]')) return false;
        var label=controlLabel(el);
        return /search|query|keyword|filter|name|student|staff|teacher|parent|guardian/.test(label);
      });
    if(!candidates.length) {
      var noSearch='I am on the '+type+' page, but cannot find a visible search field. Please use the page search controls.';
      setStatus(noSearch); speak(noSearch); return false;
    }
    function rank(el) {
      var label=controlLabel(el), score=0;
      if(el.type==='search') score+=50;
      if(/search|query|keyword/.test(label)) score+=35;
      if(new RegExp(type).test(label)) score+=25;
      if(/name/.test(label)) score+=15;
      if(/sidebar|menu/.test(label)) score-=100;
      return score;
    }
    candidates.sort(function(a,b){return rank(b)-rank(a);});
    if(candidates.length>1 && rank(candidates[0])===rank(candidates[1])) {
      var clarify='I found more than one possible search field. Please use the search field in the '+type+' list, then ask me to read the selected record.';
      setStatus(clarify); speak(clarify); return false;
    }
    var input=candidates[0]; input.focus(); input.value=name;
    input.dispatchEvent(new Event('input',{bubbles:true}));
    input.dispatchEvent(new Event('change',{bubbles:true}));
    var form=input.closest('form');
    if(form && (form.method||'get').toLowerCase()==='get') {
      setStatus('Searching the '+type+' list for '+name+'. I will not open a result automatically.');
      submitControl(input);
    } else {
      var review='Search text entered for '+name+'. Review it and press the page Search button. I will not open a record automatically.';
      setStatus(review); speak(review);
    }
    return true;
  }

  function applyFilter(field,value) {
    var selects=Array.prototype.slice.call(document.querySelectorAll('select')).filter(isVisible);
    var wanted=norm(value), key=norm(field||'');
    if(!wanted){setStatus('Please say the filter value.');return false;}
    var ranked=selects.map(function(el){return {el:el,label:controlLabel(el)};}).filter(function(x){return !key || x.label.indexOf(key)>=0 || ((key==='grade'||key==='class') && /grade|class/.test(x.label)) || (key==='status' && /status|active/.test(x.label));});
    if(!ranked.length && !key) ranked=selects.map(function(el){return {el:el,label:controlLabel(el)};});
    var match=null;
    for(var i=0;i<ranked.length&&!match;i++){
      var opts=Array.prototype.slice.call(ranked[i].el.options||[]);
      for(var j=0;j<opts.length;j++){
        var label=norm(opts[j].textContent), val=norm(opts[j].value);
        if(label===wanted || val===wanted || (wanted==='active' && /active/.test(label) && !/inactive/.test(label)) || (wanted==='inactive' && /inactive/.test(label)) || (wanted==='registered' && /registered/.test(label)) || (wanted==='unregistered' && /unregistered|no face/.test(label)) || (wanted==='all' && /^all\b/.test(label)) || (wanted.length>1 && label.indexOf(wanted)>=0) || (/^\d+$/.test(wanted) && new RegExp('(?:^|\\D)'+wanted+'(?:$|\\D)').test(label))) {match={el:ranked[i].el,option:opts[j]};break;}
      }
    }
    if(!match){setStatus('I could not find that filter option on this page. Try saying the filter name and value exactly as shown.');speak('That filter option is not available on this page.');return false;}
    match.el.value=match.option.value;match.el.dispatchEvent(new Event('change',{bubbles:true}));
    submitControl(match.el);return true;
  }
  function clearPageFilters() {
    var form=document.querySelector('form#filterForm, form[action][method="get"]');
    if(form){var inputs=form.querySelectorAll('input:not([type=hidden]),select,textarea');Array.prototype.forEach.call(inputs,function(el){if(el.tagName==='SELECT')el.selectedIndex=0;else el.value='';});submitControl(inputs[0]||form);return true;}
    var clear=Array.prototype.slice.call(document.querySelectorAll('a,button')).find(function(el){return isVisible(el)&&/clear (search|filter)|reset filter/i.test(norm(el.innerText||el.getAttribute('aria-label')));});
    if(clear){clear.click();return true;}
    setStatus('I could not find filter controls to clear on this page.');return false;
  }
  function clickVisibleByWords(words) {
    var nodes=Array.prototype.slice.call(document.querySelectorAll('a[href],button,input[type=submit]')).filter(isVisible);
    var hits=nodes.filter(function(el){var t=norm((el.innerText||el.value||'')+' '+(el.getAttribute('aria-label')||'')+' '+(el.title||''));return words.some(function(w){return t===w||t.indexOf(w)>=0;});});
    if(hits.length===1){hits[0].click();return true;} return false;
  }
  function sortPage(field, direction) {
    var selects=Array.prototype.slice.call(document.querySelectorAll('select')).filter(isVisible);
    var sortSelect=selects.find(function(el){return /sort|order|ordering/.test(controlLabel(el));});
    if(sortSelect){var key=norm(field),opts=Array.prototype.slice.call(sortSelect.options);var op=opts.find(function(o){var t=norm(o.textContent+' '+o.value);return t.indexOf(key)>=0 && (direction!=='desc'||/desc|newest|highest|z to a/.test(t));});if(op){sortSelect.value=op.value;sortSelect.dispatchEvent(new Event('change',{bubbles:true}));submitControl(sortSelect);return true;}}
    var header=Array.prototype.slice.call(document.querySelectorAll('th a,th button,[role=columnheader] a')).filter(isVisible).find(function(el){return norm(el.innerText||el.textContent).indexOf(norm(field))>=0;});
    if(header){header.click();return true;}
    setStatus('I could not find a supported sort control for '+field+' on this page.');return false;
  }
  function pageMove(direction) {
    var terms=direction==='next'
      ? ['next page','next','›','»','→']
      : ['previous page','previous','prev','‹','«','←'];
    var containers=Array.prototype.slice.call(document.querySelectorAll(
      'nav[aria-label*="pag"],.pagination,[role="navigation"],.dataTables_paginate'
    )).filter(isVisible);
    var scope=containers.length?containers: [document];
    var candidates=[];
    scope.forEach(function(parent){
      Array.prototype.forEach.call(parent.querySelectorAll('a[href],button,[role="button"]'),function(el){
        if(!isVisible(el)||el.getAttribute('aria-disabled')==='true'||
          el.disabled||el.closest('.disabled,[aria-disabled="true"]'))return;
        var label=norm((el.innerText||el.textContent||'')+' '+
          (el.getAttribute('aria-label')||'')+' '+(el.title||''));
        if(!label)return;
        var exact=terms.some(function(t){return label===norm(t);});
        if(exact)candidates.push(el);
      });
    });
    candidates=Array.from(new Set(candidates));
    if(candidates.length===1){candidates[0].click();return true;}
    if(candidates.length>1){
      setStatus('I found multiple '+direction+' page controls. Please use the page controls directly.');
      speak('I found more than one matching page control.');return false;
    }
    setStatus('There is no unambiguous, enabled '+direction+' page control on this page.');
    speak('I could not identify a safe '+direction+' page control.');return false;
  }
  function setDateRange(from,to) {
    var dates=Array.prototype.slice.call(document.querySelectorAll('input[type=date]')).filter(isVisible);
    if(dates.length<2){setStatus('This page does not expose both start and end date controls.');return false;}
    dates[0].value=from;dates[1].value=to;
    [dates[0],dates[1]].forEach(function(el){el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));});
    return submitControl(dates[0]);
  }
  function handleSearchFilter(c) {
    var m=c.match(/^(?:search for|search|find|look for)\s+(.+)$/);
    if(m)return searchPage(m[1]);
    if(/^(?:clear search|clear filters|reset filters|remove filters|show all records)$/.test(c))return clearPageFilters();
    m=c.match(/^(?:sort|order) (?:by )?(.+?)(?: (ascending|descending|asc|desc|alphabetically|newest first|oldest first))?$/);
    if(m){var d=/descending|desc|newest|z to a/.test(m[2]||'')?'desc':'asc';var f=norm(m[1]).replace(/ (ascending|descending|asc|desc|alphabetically|newest first|oldest first)$/,'');return sortPage(f,d);}
    if(/^(?:next page|go to next page|show next page)$/.test(c))return pageMove('next');
    if(/^(?:previous page|go to previous page|go back a page)$/.test(c))return pageMove('previous');
    m=c.match(/^(?:filter(?: by)?|set filter|show)\s+(status|grade|class|face|position|role|department|category|type|term|year|section|gender|payment status|attendance status)\s+(?:to|is|equals)?\s*(.+)$/);
    if(m)return applyFilter(m[1],m[2]);
    m=c.match(/^(?:show|filter)\s+(active|inactive|registered|unregistered|paid|unpaid|pending|approved|rejected|present|absent)\s+(?:students|staff|teachers|parents|payments|invoices|applications|records)?$/);
    if(m){var v=m[1],k=/registered|unregistered/.test(v)?'face':/paid|unpaid/.test(v)?'payment status':/present|absent/.test(v)?'attendance status':'status';return applyFilter(k,v);}
    m=c.match(/^filter\s+(?:grade|class)\s+(.+)$/); if(m)return applyFilter('grade',m[1]);
    m=c.match(/^show (.+?) in (.+)$/); if(m){var value=m[1],context=m[2];var ok=applyFilter('status',value);if(ok)applyFilter('class',context);return ok;}
    m=c.match(/^(?:show|filter) (?:from )?(\d{4}-\d{2}-\d{2}) (?:to|through|until) (\d{4}-\d{2}-\d{2})$/);
    if(m)return setDateRange(m[1],m[2]);
    return false;
  }

  // Read-only page awareness: summarize visible headings and introductory text,
  // deliberately excluding tables, forms, dialogs, and record-level content.
  function currentPageTitle() {
    var selectors = ['main h1', '[role="main"] h1', '.page-header h1', 'h1'];
    for (var i=0;i<selectors.length;i++) {
      var el=document.querySelector(selectors[i]);
      if (el && isVisible(el) && norm(el.textContent)) return el.textContent.trim();
    }
    return document.title || 'this page';
  }
  function pageSummary() {
    var title=currentPageTitle();
    var main=document.querySelector('main,[role="main"]') || document.body;
    var parts=[];
    var selectors='main h2, main h3, [role="main"] h2, [role="main"] h3, main p, [role="main"] p, .page-description, .page-subtitle';
    var nodes=Array.prototype.slice.call(main.querySelectorAll(selectors));
    nodes.forEach(function(el){
      if(parts.length>=4 || !isVisible(el) || el.closest('table,form,[role="dialog"],[hidden],[aria-hidden="true"]')) return;
      var t=String(el.innerText || el.textContent || '').replace(/\s+/g,' ').trim();
      if(t && t.length>12 && parts.indexOf(t)<0) parts.push(t.slice(0,150));
    });
    return {title:title, details:parts, text:('You are on '+title+'. '+parts.join('. ')).slice(0,520)};
  }
  function readPageSummary() {
    var summary=pageSummary();
    setStatus(summary.details.length ? 'Page summary: '+summary.title+'.' : 'You are on '+summary.title+'. No short page description is visible.');
    speak(summary.text);
    return true;
  }
  function explainPageContext() {
    var title=currentPageTitle();
    var message='You are currently on '+title+'. I can summarize this page, search visible page fields, or navigate to a page available in your account.';
    setStatus(message); speak(message); return true;
  }

  // Read only a row the user explicitly selected; omit potentially sensitive columns.
  function readSelectedRecord() {
    var candidates=Array.prototype.slice.call(document.querySelectorAll('tr[aria-selected="true"], [role="row"][aria-selected="true"]'));
    Array.prototype.forEach.call(document.querySelectorAll('tr, [role="row"]'),function(row){
      if(row.querySelector('input[type="checkbox"]:checked') && candidates.indexOf(row)<0)candidates.push(row);
    });
    var rows=candidates.filter(function(row){return isVisible(row) && !row.closest('thead,[hidden],[aria-hidden="true"]');});
    if(rows.length!==1){
      var guidance=rows.length>1 ? 'More than one row is selected. Select exactly one record, then ask me to read the selected record.' : 'No record is explicitly selected. Select one row on the current page, then ask me to read the selected record.';
      setStatus(guidance); speak(guidance); return false;
    }
    var row=rows[0], cells=Array.prototype.slice.call(row.querySelectorAll('th,td,[role="cell"],[role="gridcell"]'));
    var table=row.closest('table,[role="grid"]'), headers=[];
    if(table){var headerRow=table.querySelector('thead tr,[role="rowgroup"] [role="row"]');if(headerRow)headers=Array.prototype.slice.call(headerRow.querySelectorAll('th,[role="columnheader"]')).map(function(h){return norm(h.innerText||h.textContent);});}
    var blocked=/password|secret|token|phone|mobile|email|address|date of birth|birth|medical|health|diagnos|allerg|guardian contact|emergency contact|account number|bank|salary|fee balance|payment detail/i;
    var values=[];
    cells.forEach(function(cell,index){
      var label=headers[index]||''; if(blocked.test(label))return;
      var value=String(cell.innerText||cell.textContent||'').replace(/\s+/g,' ').trim();
      if(!value || /^(select|view|edit|delete|actions?)$/i.test(value))return;
      if(value.length>100)value=value.slice(0,100);
      values.push((label ? label+': ' : '')+value);
    });
    if(!values.length){var empty='The selected row has no readable non-sensitive summary.';setStatus(empty);speak(empty);return false;}
    setStatus('Reading the selected record summary. Sensitive columns are omitted.');
    speak(('Selected record. '+values.slice(0,8).join('. ')).slice(0,650)); return true;
  }
  function smartFollowUp() {
    var title=currentPageTitle();
    var message='On '+title+', you can ask me to read the selected record, read the page summary, search visible fields, apply an available filter, move to the next page, or navigate to another page you can access. I will not choose a record or perform a sensitive change for you.';
    setStatus(message); speak(message); return true;
  }

  function showCommandHelp(announce) {
    var help=document.getElementById("eduai-voice-help");
    var panel=document.getElementById("eduai-voice-panel");
    var launcher=document.getElementById("eduai-voice-launcher");
    if(panel){panel.hidden=false;if(launcher)launcher.setAttribute("aria-expanded","true");}
    if(help){help.hidden=false;help.setAttribute("aria-expanded","true");}
    var message="Command help is open. Try open students, search for Ama, filter status active, next page, or scroll to top.";
    setStatus(message);
    if(announce) speak(message);
  }
  // Patch 39: stage short, read-only multi-step requests for explicit confirmation.
  // Only local page-awareness and scrolling commands are chainable. Search, navigation,
  // filtering, sorting, form submission, and record mutations are never chained.
  var pendingVoicePlan = null;
  function classifySafeStep(command) {
    var c=norm(command);
    if (/^(where am i|what page is this|which page am i on|current page|describe this page)$/.test(c)) return 'context';
    if (/^(read page|read this page|read page summary|summarize this page|page summary|read summary)$/.test(c)) return 'summary';
    if (/^(read selected record|read selected student|read this record|read this student|read selected row|read record summary)$/.test(c)) return 'record';
    if (/^(what else can i do|what can i do here|suggest commands|smart help|what are my options)$/.test(c)) return 'followup';
    if (/^(scroll to top|go to top|page top)$/.test(c)) return 'top';
    if (/^(scroll to bottom|go to bottom|page bottom)$/.test(c)) return 'bottom';
    if (/^(scroll down|page down)$/.test(c)) return 'down';
    if (/^(scroll up|page up)$/.test(c)) return 'up';
    return null;
  }
  function runSafeStep(step) {
    var kind=classifySafeStep(step);
    if(kind==='context') return explainPageContext();
    if(kind==='summary') return readPageSummary();
    if(kind==='record') return readSelectedRecord();
    if(kind==='followup') return smartFollowUp();
    if(kind==='top'){window.scrollTo({top:0,behavior:'smooth'});setStatus('Scrolled to the top.');return true;}
    if(kind==='bottom'){window.scrollTo({top:document.body.scrollHeight,behavior:'smooth'});setStatus('Scrolled to the bottom.');return true;}
    if(kind==='down'){window.scrollBy({top:Math.max(400,window.innerHeight*.75),behavior:'smooth'});setStatus('Scrolled down.');return true;}
    if(kind==='up'){window.scrollBy({top:-Math.max(400,window.innerHeight*.75),behavior:'smooth'});setStatus('Scrolled up.');return true;}
    return false;
  }
  function clearVoicePlan() {
    pendingVoicePlan=null;
    var box=document.getElementById('eduai-voice-plan');
    if(box){box.hidden=true;box.innerHTML='';}
  }
  function stageVoicePlan(raw) {
    var pieces=String(raw||'').split(/\s+(?:and then|then)\s+/i).map(function(x){return x.trim();}).filter(Boolean);
    if(pieces.length<2) return false;
    if(pieces.length>3 || pieces.some(function(x){return !classifySafeStep(x);})) {
      var clarify='I can combine up to three read-only page actions, such as “read page summary then scroll to bottom”. Search, navigation, filters and record changes must be requested separately. Please split your request into supported steps.';
      setStatus(clarify);speak(clarify);return true;
    }
    pendingVoicePlan=pieces;
    var box=document.getElementById('eduai-voice-plan');
    if(!box){setStatus('I understood a multi-step request, but the confirmation panel is unavailable. Please issue one command at a time.');return true;}
    var summary=pieces.map(function(x,i){return (i+1)+'. '+x;}).join('\n');
    box.innerHTML='<div class="eduai-voice-plan-title">Review these read-only steps:</div><ol>'+pieces.map(function(x){var li=document.createElement('li');li.textContent=x;return '<li>'+escapePlanText(x)+'</li>';}).join('')+'</ol><div class="eduai-voice-plan-actions"><button type="button" class="btn btn-primary btn-sm" id="eduai-voice-plan-confirm">Confirm steps</button><button type="button" class="btn btn-outline-secondary btn-sm" id="eduai-voice-plan-cancel">Cancel</button></div>';
    box.hidden=false;
    setStatus('I understood '+pieces.length+' steps. Review them and confirm before I run anything.');
    return true;
  }
  function escapePlanText(value) {
    return String(value).replace(/[&<>"']/g,function(ch){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];});
  }
  function execute(raw) {
    var c = norm(raw); if (!c) return;
    if (stageVoicePlan(raw)) return;
    if (/^(help|what can i say|voice help|commands|show commands|command help|navigation help|help me navigate)$/.test(c)) {
      showCommandHelp(true); return;
    }
    if (/^(where am i|what page is this|which page am i on|current page|describe this page)$/.test(c)) { explainPageContext(); return; }
    if (/^(read page|read this page|read page summary|summarize this page|page summary|read summary)$/.test(c)) { readPageSummary(); return; }

    if (/^(read selected record|read selected student|read this record|read this student|read selected row|read record summary)$/.test(c)) { readSelectedRecord(); return; }
    var entityMatch=c.match(/^(?:find|search for|look for|identify) (student|staff member|staff|teacher|parent|guardian) (.+)$/);
    if(entityMatch) {
      var entityType=entityMatch[1].replace('staff member','staff').replace('guardian','parent');
      searchEntity(entityType,entityMatch[2]); return;
    }
    entityMatch=c.match(/^find (.+) (?:in|among) (students|staff|teachers|parents)$/);
    if(entityMatch) {
      searchEntity(matchText(entityMatch[2]).replace(/s$/,''),entityMatch[1]); return;
    }
    if (/^(what else can i do|what can i do here|suggest commands|smart help|what are my options)$/.test(c)) { smartFollowUp(); return; }    if (/^(show me this student.?s details|open this student.?s details|show this student.?s details)$/.test(c)) {
      var hasStudentContext=/student|learner|pupil/.test(norm(currentPageTitle()+' '+location.pathname));
      var guidance=hasStudentContext ? 'I cannot safely choose a student record by voice from this page. Select the intended student row, then ask me to read the page summary.' : 'I cannot identify a student from the current page. Open the student list and select the intended record first.';
      setStatus(guidance); speak(guidance); return;
    }
    if (handleSearchFilter(c)) return;
    if (/^(stop listening|turn off listening|stop voice|stop microphone)$/.test(c)) { stop(true); setStatus("Voice listening stopped."); return; }
    if (/^(stop speaking|be quiet|stop talking)$/.test(c)) {
      if (window.speechSynthesis) window.speechSynthesis.cancel(); setStatus("Speech stopped."); return;
    }
    if (/^(go back|back|previous page|return to previous page)$/.test(c)) { history.back(); return; }
    if (/^(go forward|forward|next page)$/.test(c)) { history.forward(); return; }
    if (/^(refresh|reload page)$/.test(c)) { location.reload(); return; }
    if (/^(scroll to top|go to top|page top)$/.test(c)) { window.scrollTo({top:0,behavior:"smooth"}); setStatus("Scrolled to the top."); return; }
    if (/^(scroll to bottom|go to bottom|page bottom)$/.test(c)) { window.scrollTo({top:document.body.scrollHeight,behavior:"smooth"}); setStatus("Scrolled to the bottom."); return; }
    if (/^(scroll down|page down)$/.test(c)) { window.scrollBy({top:Math.max(400,window.innerHeight*.75),behavior:"smooth"}); setStatus("Scrolled down."); return; }
    if (/^(scroll up|page up)$/.test(c)) { window.scrollBy({top:-Math.max(400,window.innerHeight*.75),behavior:"smooth"}); setStatus("Scrolled up."); return; }
    var prefixes = ["please take me to ","take me to ","navigate to ","go to ","open ","show me ","show ","visit ","i want to see ","take me back to "];
    var target = c;
    for (var i=0;i<prefixes.length;i++) if (c.indexOf(prefixes[i])===0) { target=c.slice(prefixes[i].length).trim(); break; }
    target = target.replace(/^the /,"").replace(/ page$/," ").trim();
    if (/^(home|home page|main page)$/.test(target)) target="dashboard";
    navigate(target);
  }
  function updateButton() {
    var b=document.getElementById("eduai-voice-listen");
    if (b) b.innerHTML = listening ? '<i class="bi bi-mic-mute-fill" aria-hidden="true"></i> Stop listening' : '<i class="bi bi-mic-fill" aria-hidden="true"></i> Start listening';
    var l=document.getElementById("eduai-voice-launcher");
    if (l) { l.classList.toggle("is-listening",listening); l.setAttribute("aria-label",listening?"EduAI voice assistant listening":"Open EduAI Voice Assistant"); }
  }
  function stop(clearSession) {
    manuallyStopped=true; listening=false; wakeArmed=false;
    if (restartTimer) { clearTimeout(restartTimer); restartTimer=null; }
    if (clearSession) { sessionStorage.removeItem("eduaiVoiceMode"); sessionStorage.removeItem("eduaiVoiceEngine"); }
    if (recognition) {
      recognition.onend=null; recognition.onerror=null;
      try { recognition.stop(); } catch(e) {}
      recognition=null;
    }
    updateButton();
  }
  function processTranscript(text) {
    var raw=String(text||"").trim();
    showTranscript(raw);
    if (mode==="wake") {
      var m=raw.match(wakePhrase);
      if (!wakeArmed && !m) return;
      if (!wakeArmed && m) {
        var remainder=raw.slice(m.index+m[0].length).trim();
        if (remainder) { execute(remainder); }
        else { wakeArmed=true; setStatus("Wake word heard. Say your English command now."); speak("Yes?"); }
        return;
      }
      if (wakeArmed) { wakeArmed=false; execute(raw); }
    } else execute(raw);
  }
  async function checkOfflineLanguage() {
    if (!Recognition) return false;
    if (typeof Recognition.available !== "function" || typeof Recognition.install !== "function") return false;
    try {
      var state=await Recognition.available({langs:[language],processLocally:true});
      if (state==="available") return true;
      if (state==="downloadable" || state==="downloading") {
        setStatus("Downloading the English offline speech pack. Keep this page open and connected until installation finishes.");
        var ok=await Recognition.install({langs:[language]});
        return !!ok;
      }
      return false;
    } catch(e) { return false; }
  }
  async function start() {
    if (!Recognition) { setStatus("This browser does not provide speech recognition. Typed commands remain available."); return; }
    if (isSecureContext===false) { setStatus("Microphone access requires HTTPS (localhost is supported)."); return; }
    if (listening) { stop(true); setStatus("Voice listening stopped."); return; }
    manuallyStopped=false;
    sessionStorage.setItem("eduaiVoiceMode", mode);
    sessionStorage.setItem("eduaiVoiceEngine", engine);
    var local=false;
    if (engine==="offline") {
      local=await checkOfflineLanguage();
      if (!local) {
        setStatus("Offline English speech recognition is unavailable in this browser or the English language pack is not installed. Choose Online mode, or use typed commands.");
        return;
      }
    }
    beginRecognition(local);
  }
  function beginRecognition(local) {
    if (manuallyStopped) return;
    try {
      recognition=new Recognition();
      recognition.lang=language;
      recognition.continuous=true;
      recognition.interimResults=true;
      recognition.maxAlternatives=1;
      if ("processLocally" in recognition) recognition.processLocally=!!local;
      else if (local) { setStatus("This browser cannot force local speech processing."); return; }
      listening=true; updateButton();
      setStatus((local?"Offline English recognition":"Online English recognition")+
        (mode==="wake"?" active. Say “Hey EduAI” to begin.":" active. Speak a command."));
      showTranscript("Listening…");
      recognition.onresult=function(ev) {
        for (var i=ev.resultIndex;i<ev.results.length;i++) {
          var r=ev.results[i];
          if (r && r[0]) {
            showTranscript(r[0].transcript);
            if (r.isFinal) processTranscript(r[0].transcript);
          }
        }
      };
      recognition.onerror=function(ev) {
        if (ev.error==="not-allowed" || ev.error==="service-not-allowed") {
          stop(true); setStatus("Microphone permission or speech service was denied. Check browser permissions."); return;
        }
        setStatus("Speech recognition issue: "+ev.error+". The assistant will try to reconnect if listening remains enabled.");
      };
      recognition.onend=function() {
        recognition=null;
        if (!manuallyStopped && sessionStorage.getItem("eduaiVoiceMode")) {
          restartTimer=setTimeout(function(){ if (!manuallyStopped) beginRecognition(local); },500);
        } else { listening=false; updateButton(); }
      };
      recognition.start();
    } catch(e) {
      recognition=null; listening=false; updateButton();
      setStatus("Could not start the microphone. Please try again or use typed commands.");
    }
  }
  function build() {
    if (!document.body || document.getElementById("eduai-voice-launcher")) return;
    var launcher=document.createElement("button");
    launcher.type="button"; launcher.id="eduai-voice-launcher";
    launcher.setAttribute("aria-label","Open EduAI Voice Assistant"); launcher.setAttribute("aria-expanded","false");
    launcher.innerHTML='<i class="bi bi-mic-fill" aria-hidden="true"></i>';
    var panel=document.createElement("section");
    panel.id="eduai-voice-panel"; panel.setAttribute("aria-label","EduAI Voice Assistant"); panel.hidden=true;
    panel.innerHTML=
      '<div class="d-flex justify-content-between align-items-center mb-2"><strong><i class="bi bi-soundwave me-1" aria-hidden="true"></i>EduAI Voice Assistant</strong><button type="button" class="btn btn-sm btn-outline-secondary" id="eduai-voice-close" aria-label="Close voice assistant"><i class="bi bi-x-lg"></i></button></div>'+
      '<p class="small mb-2">English voice navigation for pages available to your account.</p>'+
      '<label class="form-label small mb-1" for="eduai-voice-mode">Listening mode</label>'+
      '<select class="form-select form-select-sm mb-2" id="eduai-voice-mode"><option value="continuous">Continuous listening</option><option value="wake">Hey EduAI wake word</option></select>'+
      '<label class="form-label small mb-1" for="eduai-voice-engine">Recognition engine</label>'+
      '<select class="form-select form-select-sm mb-2" id="eduai-voice-engine"><option value="offline">Offline English (on-device)</option><option value="online">Online fallback</option></select>'+
      '<label class="form-label small mb-1" for="eduai-voice-language">English accent</label>'+
      '<select class="form-select form-select-sm mb-2" id="eduai-voice-language"><option value="en-US">English (US)</option><option value="en-GB">English (UK)</option><option value="en-GH">English (Ghana, if supported)</option></select>'+
      '<div class="eduai-voice-transcript mb-2" id="eduai-voice-transcript" aria-live="polite">Your spoken command will appear here.</div>'+
      '<div class="eduai-voice-actions mb-2"><button type="button" class="btn btn-primary btn-sm" id="eduai-voice-listen"><i class="bi bi-mic-fill" aria-hidden="true"></i> Start listening</button></div>'+
      '<form id="eduai-voice-command-form" class="eduai-voice-actions"><input class="form-control form-control-sm" id="eduai-voice-command" type="text" maxlength="160" placeholder="Or type: open students" autocomplete="off"><button type="submit" class="btn btn-outline-primary btn-sm">Go</button></form>'+
      '<div class="eduai-voice-status mt-2" id="eduai-voice-status" role="status">Offline mode checks for a locally installed English speech pack. Initial installation requires internet.</div>'+
      '<div class="eduai-voice-plan mt-2" id="eduai-voice-plan" aria-live="polite" hidden></div>'+
      '<div class="eduai-voice-help-toggle mt-3"><button type="button" class="btn btn-outline-secondary btn-sm w-100" id="eduai-voice-help-toggle" aria-controls="eduai-voice-help" aria-expanded="false"><i class="bi bi-question-circle me-1" aria-hidden="true"></i>Command help and examples</button></div>'+
      '<div id="eduai-voice-help" class="eduai-voice-help mt-2" hidden>'+
        '<div class="eduai-voice-help-group"><strong>Navigate</strong><p>Open a page available in your account.</p><div class="eduai-voice-examples"><button type="button" data-voice-command="open dashboard">Open dashboard</button><button type="button" data-voice-command="open students">Open students</button><button type="button" data-voice-command="open attendance">Open attendance</button><button type="button" data-voice-command="open finance">Open finance</button><button type="button" data-voice-command="go back">Go back</button></div></div>'+
        '<div class="eduai-voice-help-group"><strong>Search and filter</strong><p>These commands use controls on the current page.</p><div class="eduai-voice-examples"><button type="button" data-voice-command="search for Ama">Search for Ama</button><button type="button" data-voice-command="filter status active">Filter status active</button><button type="button" data-voice-command="filter class Basic 5">Filter class Basic 5</button><button type="button" data-voice-command="show unpaid invoices">Show unpaid invoices</button><button type="button" data-voice-command="clear filters">Clear filters</button></div></div>'+
        '<div class="eduai-voice-help-group"><strong>Lists and page controls</strong><p>Only works when the matching control is visible.</p><div class="eduai-voice-examples"><button type="button" data-voice-command="sort by name ascending">Sort by name ascending</button><button type="button" data-voice-command="next page">Next page</button><button type="button" data-voice-command="previous page">Previous page</button></div></div>'+
        '<div class="eduai-voice-help-group"><strong>Find a person</strong><p>Searches the matching list and never opens a record automatically.</p><div class="eduai-voice-examples"><button type="button" data-voice-command="find student Ama Mensah">Find student Ama Mensah</button><button type="button" data-voice-command="find teacher Kofi Boateng">Find teacher Kofi Boateng</button><button type="button" data-voice-command="find parent Ama Mensah">Find parent Ama Mensah</button></div></div>'+
        '<div class="eduai-voice-help-group"><strong>Understand the current page</strong><p>Read-only assistance based on visible page headings and introductory text.</p><div class="eduai-voice-examples"><button type="button" data-voice-command="where am I">Where am I?</button><button type="button" data-voice-command="read page summary">Read page summary</button><button type="button" data-voice-command="read selected record">Read selected record</button><button type="button" data-voice-command="what else can i do">What else can I do?</button><button type="button" data-voice-command="read page summary then scroll to bottom">Read summary then scroll</button></div></div>'+
        '<div class="eduai-voice-help-group"><strong>Page movement and voice</strong><div class="eduai-voice-examples"><button type="button" data-voice-command="scroll to top">Scroll to top</button><button type="button" data-voice-command="scroll to bottom">Scroll to bottom</button><button type="button" data-voice-command="stop listening">Stop listening</button><button type="button" data-voice-command="stop speaking">Stop speaking</button></div></div>'+
        '<p class="eduai-voice-help-note mb-0">Say “help” or “command help” at any time. In wake-word mode, begin with “Hey EduAI”. Navigation is restricted to visible links rendered for your signed-in account. “Where am I?” identifies the current page; “read page summary” reads visible headings and introductory text, not table records. “Read selected record” requires exactly one explicitly selected visible row and omits columns that appear sensitive. “Find student/teacher/parent/staff [name]” searches only the matching list page; it never opens a record automatically. Search, filter, sort and pagination commands require matching controls on the current page. Pagination runs only when one enabled, clearly labelled control matches. Multi-step requests are limited to up to three read-only page actions and require confirmation; searches and navigation must be requested separately.</p>'+
      '</div>'+
      '<div class="eduai-voice-hint mt-2">Tip: say “help” for the full command guide. Continuous mode accepts repeated commands; wake mode waits for “Hey EduAI”.</div>';
    document.body.appendChild(launcher); document.body.appendChild(panel);
    var modeEl=document.getElementById("eduai-voice-mode"), engineEl=document.getElementById("eduai-voice-engine"), langEl=document.getElementById("eduai-voice-language");
    modeEl.value=mode; engineEl.value=engine; langEl.value=language;
    launcher.addEventListener("click",function(){panel.hidden=!panel.hidden;launcher.setAttribute("aria-expanded",String(!panel.hidden));if(!panel.hidden)document.getElementById("eduai-voice-command").focus();});
    document.getElementById("eduai-voice-close").addEventListener("click",function(){panel.hidden=true;launcher.setAttribute("aria-expanded","false");});
    var planBox=document.getElementById("eduai-voice-plan");
    planBox.addEventListener("click",function(e){
      if(e.target.id==='eduai-voice-plan-cancel'){clearVoicePlan();setStatus('Multi-step request cancelled.');return;}
      if(e.target.id==='eduai-voice-plan-confirm' && pendingVoicePlan){
        var steps=pendingVoicePlan.slice();clearVoicePlan();
        setStatus('Running your confirmed read-only steps.');
        voiceSequenceMode=true;
        steps.forEach(function(step){runSafeStep(step);});
        voiceSequenceMode=false;
      }
    });
    var helpToggle=document.getElementById("eduai-voice-help-toggle");
    helpToggle.addEventListener("click",function(){
      var help=document.getElementById("eduai-voice-help");
      help.hidden=!help.hidden;helpToggle.setAttribute("aria-expanded",String(!help.hidden));
    });
    document.getElementById("eduai-voice-help").addEventListener("click",function(e){
      var button=e.target.closest("[data-voice-command]");
      if(!button)return;
      var input=document.getElementById("eduai-voice-command");
      input.value=button.getAttribute("data-voice-command")||"";
      input.focus();
      showTranscript(input.value);
      setStatus("Example loaded. Press Go or edit the command before running it.");
    });
    document.getElementById("eduai-voice-listen").addEventListener("click",start);
    modeEl.addEventListener("change",function(){mode=modeEl.value;sessionStorage.setItem("eduaiVoiceMode",mode);wakeArmed=false;if(listening){stop(false);manuallyStopped=false;start();}});
    engineEl.addEventListener("change",function(){engine=engineEl.value;sessionStorage.setItem("eduaiVoiceEngine",engine);if(listening){stop(false);manuallyStopped=false;start();}});
    langEl.addEventListener("change",function(){language=langEl.value;if(listening){stop(false);manuallyStopped=false;start();}});
    document.getElementById("eduai-voice-command-form").addEventListener("submit",function(e){e.preventDefault();var i=document.getElementById("eduai-voice-command");if(i.value.trim()){showTranscript(i.value);execute(i.value);i.value="";}});
    if (!Recognition) document.getElementById("eduai-voice-listen").disabled=true;
    if (sessionStorage.getItem("eduaiVoiceMode") && Recognition) {
      setStatus("Restoring your previous listening session. Your browser may require a fresh microphone gesture.");
      setTimeout(function () {
        if (sessionStorage.getItem("eduaiVoiceMode")) start();
      }, 350);
    }
  }
  if (document.readyState==="loading") document.addEventListener("DOMContentLoaded",build); else build();
})();