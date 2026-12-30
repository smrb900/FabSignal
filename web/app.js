'use strict';
const $=id=>document.getElementById(id), app=$('app'), nav=document.querySelector('nav');
const clean='<!doctype html>'+document.documentElement.outerHTML;
function download(name,data,mime='text/csv'){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([data],{type:mime})); a.download=name; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$('offline').onclick=()=>download('FabSignal.html',clean,'text/html;charset=utf-8');
const sum=a=>a.reduce((s,v)=>s+v,0), mean=a=>sum(a)/a.length;
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—', fmt=x=>Number.isFinite(x)?+x.toPrecision(5):'—';
const badge=(s,w=false)=>`<span class="tag ${w?'red':''}">${s}</span>`;
const title=(tag,name,desc)=>`<div class="eyebrow">${tag}</div><h1>${name}</h1><p>${desc}</p>`;
const cards=a=>'<div class="metrics">'+a.map(([k,v])=>`<div class="metric"><span>${k}</span><b>${v}</b></div>`).join('')+'</div>';
const opts=(items,i=0)=>items.map((s,j)=>`<option value="${j}" ${i===j?'selected':''}>${s}</option>`).join('');
const select=(label,id,items,i)=>`<label>${label}<select id="${id}">${opts(items,i)}</select></label>`;
const table=(head,rows)=>`<div class="scroll"><table><thead><tr>${head.map(v=>'<th>'+v+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
function csv(name,rows){
  download(name,rows.map(row=>row.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n'));
}
const methods=['Individuals chart','Logistic regression','Gradient boosting'];
let model=2,signal='S001',kind=0;
function overview(){
  app.innerHTML=title('UCI SECOM   /   July – October 2008','Process overview','Explore final test outcomes and compare screening methods on historical semiconductor data.')+
  cards([['Tested records','1,567'],['Observed yield','93.36%'],['Failed tests','104'],['Measured signals','590']])+
  `<div class="grid"><section><div class="line"><h2>Daily test outcomes</h2>${select('View','mode',['Volume','Failure rate'])}</div><div id="daily" class="plot"></div><small><strong style="color:#07867d">■ Pass</strong> &nbsp; <strong style="color:#c35531">■ Fail</strong> &nbsp; · &nbsp; Hover over a bar for counts. Only dates with tests appear.</small></section>
  <section><div class="eyebrow">Chronological holdout</div><h2>Failure detection</h2><p>17 failures among 314 tests</p>
  ${D.hold.map((r,i)=>`<div class="row"><div class="line"><strong>${methods[i]}</strong>${badge(pct(r.Recall),r.Recall<.82)}</div><div class="bar"><i style="width:${100*r.Recall}%"></i></div><small>${r.TP} caught · ${r.FP} false positives</small></div>`).join('')}
  <br><button class="primary" onclick="go(1)">Compare thresholds →</button></section></div>
  <section class="line"><div><h2>Investigate a signal</h2><p>Check the largest standardized excursion in a holdout record against its training limits.</p></div><button onclick="inspectSignal(D.pred[0].Signal)">Open ${D.pred[0].Signal} →</button></section>`;
  $('mode').onchange=()=>{
    const rate=+$('mode').value, top=rate?100:Math.ceil(Math.max(...D.daily.map(r=>r[1]))/4)*4;
    const step=632/D.daily.length;
    $('daily').innerHTML=plot(top,0,D.daily.map(([day,n,f],i)=>{
      const h=rate?100*f/n:n,x=50+i*step,y=240-210*h/top;
      return `<g><title>${day} · ${n-f} pass · ${f} fail · ${pct(f/n)} failed</title>
      <rect x="${x}" y="${y}" width="${step*.82}" height="${240-y||1}" fill="${rate?'#cf623d':'#128b82'}"/>
      ${rate?'':`<rect x="${x}" y="${y}" width="${step*.82}" height="${210*f/top}" fill="#db714a"/>`}
      ${i%14===0?label(x,262,day.slice(5)):''}</g>`;
    }).join(''),rate?'Failed tests (%)':'Tests per day');
  };$('mode').onchange();
}
const label=(x,y,s)=>`<text x="${x}" y="${y}" text-anchor="middle">${s}</text>`;
function plot(hi,lo,body,name){
  return `<svg viewBox="0 0 704 278" role="img" aria-label="${name}"><text x="50" y="15">${name}</text>${[0,1,2,3,4].map(i=>`<path d="M50 ${240-52.5*i}h632" stroke="#dfe8ed"/>${label(24,244-52.5*i,+(lo+(hi-lo)*i/4).toPrecision(4))}`).join('')}${body}</svg>`;
}
function screening(){
  app.innerHTML=title('E01   /   314 holdout tests','Failure screening','Compare the saved validation cutoffs. Changing a cutoff explores the historical holdout and cannot validate a new policy.')+
  `<section><div class="buttons">${select('Method','model',methods,model)}<label>Cutoff<input id="cut" type="number" step="any"></label><input type="range" aria-label="Explore cutoff" id="slider" min="0" step="any"><button id="reset">Restore cutoff</button></div><div id="scores"></div></section>
  <section><div class="line"><h2>Record investigation</h2>${select('Show','filter',['False positives','Missed failures','Detected failures','All records'])}<button id="export">Export CSV</button></div><p>Open a signal to see its control chart. The largest deviation is a lead for investigation. It cannot identify the cause.</p><div id="rows"></div></section>`;
  const update=()=>{
    const cutoff=$('cut').valueAsNumber, field=D.hold[model].Method;
    if(!Number.isFinite(cutoff)){$('scores').textContent='Enter a cutoff.';$('rows').innerHTML='';$('export').disabled=true;return}
    $('slider').value=cutoff;
    const rows=D.pred.map(r=>({...r,score:r[field],alert:r[field]>=cutoff}));
    const tp=rows.filter(r=>r.alert&&r.fail).length,fp=rows.filter(r=>r.alert&&!r.fail).length;
    $('scores').innerHTML=cards([['Recall',pct(tp/17)],['Precision',pct(tp/(tp+fp))],['False positives',fp],['Missed failures',17-tp]])+
    badge(tp/17>=.82?'82% recall target met':'Below 82% recall',tp/17<.82)+
    ` &nbsp; ${tp+fp} reviews · ${tp} detected · Average precision ${D.hold[model].AP.toFixed(4)}<p>Training 940 · Validation 313 · Holdout 314. Model scores are precomputed. This cohort has been reviewed previously.</p>`;
    const show=rows.filter(r=>[r.alert&&!r.fail,!r.alert&&r.fail,r.alert&&r.fail,true][+$('filter').value]);
    const head=['Record','Test time','Outcome','Score','Alert','Largest deviation'];
    const row=r=>[r.record,r.time,r.fail?'Fail':'Pass',r.score,r.alert?'Yes':'No',r.Signal];
    $('rows').innerHTML=show.length?table(head,show.map(r=>[...row(r).slice(0,3),fmt(r.score),row(r)[4],`<button onclick="inspectSignal('${r.Signal}',${r.record})">${r.Signal} ↗</button>`])):'No matching records.';
    $('export').disabled=!show.length;$('export').onclick=()=>csv('screening.csv',[head,...show.map(row)]);
  };
  $('slider').oninput=()=>{$('cut').value=$('slider').value;update()};
  $('filter').onchange=$('cut').oninput=update;
  $('model').onchange=$('reset').onclick=()=>{
    model=+$('model').value;$('slider').max=model?1:Math.max(...D.pred.map(r=>r.Individuals))+.1;
    $('cut').value=D.hold[model].Cutoff;update()
  };$('reset').onclick();
}
function inspectSignal(id,record=D.pred[0].record){signal=id;kind=0;go(2);$('position').value=Math.max(0,D.records.indexOf(record)-40);$('position').oninput()}
function trace(id,method){
  const [mu,sd,data]=D.signals[id];let state=mu,pos=0,neg=0,n=0;
  return data.map((v,i)=>{
    if(v===null)return null;
    n++;let a=method===1?.2:1, second=null;
    state=a*v+(1-a)*state;
    let width=3*sd*Math.sqrt(a/(2-a)*(1-(1-a)**(2*n))),low=mu-width,high=mu+width;
    if(method===2){
      const z=(v-mu)/sd;pos=Math.max(0,pos+z-.5);neg=Math.min(0,neg+z+.5);
      state=pos;second=neg;low=-5;high=5;
    }
    const alarm=state>high||(second??state)<low;
    if(alarm)pos=neg=0;
    return {i,v,state,second,low,high,alarm};
  });
}
function spc(){
  const names=Object.keys(D.signals);
  app.innerHTML=title('Process monitoring   /   SPC','Control charts','Limits use the first 940 tests. Browse the next 627 readings in chronological order. Missing values leave the chart state unchanged.')+
  `<section><div class="line">${select('Signal','signal',names,names.indexOf(signal))}${select('Statistic','kind',['Individuals','EWMA · λ 0.2','CUSUM · k 0.5, h 5'],kind)}<label>Move through time<input type="range" id="position" min="0" max="527" value="313"></label><button id="tracecsv">Export CSV</button></div><div id="chart"></div></section>`;
  $('signal').onchange=$('kind').onchange=$('position').oninput=()=>{
    signal=names[+$('signal').value];kind=+$('kind').value;
    const start=+$('position').value, rows=trace(signal,kind).slice(start,start+100), points=rows.filter(Boolean);
    if(!points.length){$('chart').textContent='No readings here.';$('tracecsv').disabled=true;return}
    $('tracecsv').disabled=false;
    const values=points.flatMap(r=>[r.state,r.second??r.state,r.low,r.high]),hi=Math.max(...values),lo=Math.min(...values),pad=(hi-lo)*.08;
    const X=i=>50+632*(i-start)/99,Y=v=>240-210*(v-lo+pad)/(hi-lo+2*pad);
    const line=(key,color,dash='')=>`<path d="${rows.map((r,j)=>r?(rows[j-1]?'L':'M')+X(r.i)+' '+Y(r[key]):'').join(' ')}" fill="none" stroke="${color}" stroke-width="1.6" stroke-dasharray="${dash}"/>`;
    const alarms=points.filter(r=>r.alarm);
    const body=line('low','#bd5434','5 4')+line('high','#bd5434','5 4')+line('state','#007970')+(kind===2?line('second','#3367b2'):'')+
    points.map(r=>`<circle cx="${X(r.i)}" cy="${Y(r.second<r.low&&r.second!==null?r.second:r.state)}" r="${r.alarm?4:2}" fill="${r.alarm?'#ce502b':'#007970'}"><title>Record ${D.records[r.i]} · ${D.times[r.i]} · Raw ${r.v} · Statistic ${fmt(r.state)} ${r.second===null?'':fmt(r.second)}</title></circle>`).join('')+
    [0,20,40,60,80,99].map(j=>label(X(start+j),262,D.records[start+j])).join('');
    $('chart').innerHTML=`<div class="note">${alarms.length} excursions · ${points.length} observed · ${D.times[start]} to ${D.times[start+99]}</div><div class="plot">${plot(hi+pad,lo-pad,body,signal+' · statistic by record ID')}</div><small>Dashed lines mark limits. Orange points flag excursions. ${kind===2?'Both sums reset after each alarm.':''}</small>`+table(['Record','Test time','Raw','Statistic','Lower sum'],alarms.map(r=>[D.records[r.i],D.times[r.i],r.v,fmt(r.state),fmt(r.second)]));
    $('tracecsv').onclick=()=>csv('control.csv',[['Record','Time','Reading','Statistic','Lower sum','LCL','UCL','Alarm'],...rows.map((r,j)=>[D.records[start+j],D.times[start+j],r?.v,r?.state,r?.second,r?.low,r?.high,r?.alarm])])
  };$('position').oninput();
}
function validation(){
  app.innerHTML=title('Generalization   /   Phase 5','Rolling validation','Four forward windows cover 784 historical tests and 37 failures. These policies differ from the three E01 methods. Independent fab validation remains open.')+
  `<section>${select('Training gap','gap',['No gap','24 hours'])}<div id="policies"></div><small>Recall intervals use paired date bootstrap samples. A gap tests sensitivity to observations near the split.</small></section>
  <section><h2>Cost of screening · Phase 4</h2><p>Explore the original 314-record holdout. Each false alarm costs one unit. Assign a relative cost to each missed failure.</p>
  <label>Cost per miss<input id="miss" type="number" value="30" min="0" step="any"></label><div id="loss"></div>
  <a href="https://github.com/smrb900/FabSignal/blob/main/VALIDATION.md">Read validation protocol ↗</a></section>`;
  $('gap').onchange=()=>{$('policies').innerHTML=table(['Policy','Recall','95% interval','Precision','Avg precision','False positives','Misses'],D.phases.filter(r=>r.Gap==24*$('gap').value).map(r=>[r.Policy,badge(pct(r.Recall),r.Recall<.82),pct(r.RecallLow)+' – '+pct(r.RecallHigh),pct(r.Precision),fmt(r.AP),r.FP,r.FN]))};
  $('miss').oninput=()=>{
    let cost=$('miss').valueAsNumber;
    $('loss').innerHTML=cost>=0?table(['Policy','False positives','Misses','Cost units'],['Baseline','Dual alert'].map(key=>{
      let fp=D.cost.filter(r=>r[key]&&!r.fail).length, fn=D.cost.filter(r=>!r[key]&&r.fail).length;
      return [key,fp,fn,fmt(cost*fn+fp)]
    })):'Enter a nonnegative cost.'
  };$('gap').onchange();$('miss').oninput();
}
let historyRows=[],incident=false,reviewed=false;
function incidents(){
  app.innerHTML=title('Simulation   /   Local to this tab','Incident review','Practice with a synthetic chamber. Two out-of-limit readings in three open a critical incident. Three consecutive normal readings permit manual closure.')+
  `<section><div class="line"><h2>Practice chamber · 394–406 °C</h2><div id="phase"></div></div><p>Try 407, 400, 407 °C, then three readings at 400 °C. These limits are illustrative.</p>
  <div class="buttons"><label>Temperature (°C)<input type="number" id="temp" step="any" value="407"></label><button class="primary" id="add">Add reading</button><button id="normal">Add 400 °C</button><button id="ack">Acknowledge</button><button id="close">Close after review</button></div><div id="history"></div></section>
  <section><h2>Historical alert review</h2><p>Phase 3 groups alarms by multivariate pattern. Signal contributions guide investigation and cannot establish a physical root cause.</p>
  ${table(['Incident','Record','Test time','Pattern','Leading signals','Test'],D.alarms.map(r=>[r.Incident,r.record,r.time,r.Pattern,r.Signals,r.fail?'Failed':'Passed']))}</section>`;
  function show(){
    const recent=historyRows.slice(-3),violations=recent.filter(r=>r.side);
    const recovered=incident&&recent.length===3&&!violations.length;
    const status=recovered?'Recovered · open':incident?'Critical':violations.length?'Warning':'In limits';
    $('phase').innerHTML=badge(historyRows.length?status:'Ready',incident&&!recovered);
    $('ack').disabled=!incident||reviewed;$('close').disabled=!recovered||!reviewed;
    $('history').innerHTML=table(['Reading','Temperature °C','Limit check','Event'],historyRows.slice().reverse().map(r=>[r.i,r.v,r.side||'Normal',r.event]));
  }
  function add(v){
    if(!Number.isFinite(v)||v< -273.15)return;
    let side=v>406?'High':v<394?'Low':'',event='';
    const prev=historyRows.slice(-2).filter(r=>r.side);
    if(side&&prev.length&&!incident){incident=true;event=prev.at(-1).side===side?'Opened · same side':'Opened · opposite sides'}
    if(side&&reviewed){reviewed=false;event='New breach · review again'}
    historyRows.push({v,i:historyRows.length+1,side,event});show()
  }
  $('normal').onclick=()=>add(400);$('add').onclick=()=>add($('temp').valueAsNumber);
  $('ack').onclick=()=>{reviewed=true;historyRows.at(-1).event+=' · Acknowledged';show()};
  $('close').onclick=()=>{reviewed=incident=false;historyRows.at(-1).event+=' · Closed';show()};show();
}
const fields=['Thickness (nm)','Resistivity (µΩ·cm)','Residual stress (MPa)','Grain size (nm)','Sheet resistance (Ω/□)','Actual deposition (°C)'];
let design=1,field=0;
const rates={cycle:20,settle:30,rate:600};
const synthetic=[new Set(),new Set()];
const entries=D.plans.map(()=>fields.map(()=>Array(15).fill(null)));
function analyze(runs,values,blocked){
  const levels=[350,362.5,375,387.5,400];
  const groups=levels.map(temp=>{
    const a=values.filter((v,i)=>v!==null&&runs[i][3]===temp),m=mean(a);
    return {temp,n:a.length,m,sd:a.length>1?Math.sqrt(sum(a.map(v=>(v-m)**2))/(a.length-1)):NaN};
  });
  if(values.includes(null))return {groups};
  const grand=mean(values),df=blocked?8:10;
  const periods=[1,2,3].map(k=>mean(values.filter((v,i)=>runs[i][1]===k)));
  const err=values.map((v,i)=>v-groups[levels.indexOf(runs[i][3])].m-(blocked?periods[runs[i][1]-1]-grand:0));
  const mse=sum(err.map(e=>e*e))/df;
  if(!Number.isFinite(mse)||Math.sqrt(mse)<=16*Number.EPSILON*Math.max(...values.map(Math.abs)))return {groups};
  const F=3*sum(groups.map(g=>(g.m-grand)**2))/4/mse;
  // F(4, df) upper tail via the beta CDF with second shape parameter 2.
  const z=df/(df+4*F),p=z**(df/2)*(1+df/2*(1-z));
  return {groups,df,F,p,half:(blocked?2.306004135204166:2.2281388519649385)*Math.sqrt(mse/3)};
}
function doe(){
  app.innerHTML=title('Copper deposition   /   Hypothetical study','DOE planner','Five setpoints, three replicates each. Entries stay in this tab until refresh. Export before leaving. Each design has a separate worksheet.')+
  `<section><div class="buttons">${select('Run order','plan',['Sequential','Randomized blocks'],design)}${select('Response','field',fields,field)}
  <label>Cycle · min<input type="number" id="cycle" min="0" value="20"></label><label>Settle · min<input type="number" id="settle" min="0" value="30"></label><label>USD / hour<input type="number" id="rate" min="0" value="600"></label></div><div id="budget"></div><small>Illustrative inputs. First setpoint ready. Time includes stabilization at each change.</small></section>
  <div class="grid"><section><div class="line"><h2>Temperature response</h2><button id="example">Try synthetic values</button></div><div id="stat"></div></section><section><div class="line"><h2>Run sheet</h2><button id="export">Export CSV</button></div><div id="sheet"></div><small>Blank readings stay unmeasured. Synthetic values only populate an empty response.</small></section></div>`;
  function budget(){
    for(const k of Object.keys(rates))rates[k]=$(k).value;
    const [cycle,settle,rate]=['cycle','settle','rate'].map(k=>$(k).valueAsNumber);
    $('budget').innerHTML=[cycle,settle,rate].every(v=>v>=0)?table(['Design','Changes','Base time','Base cost','10% buffer, rounded up'],D.plans.map((runs,i)=>{
      const changes=runs.filter((r,j)=>j&&r[3]!==runs[j-1][3]).length,h=(15*cycle+changes*settle)/60;
      return [i?'Randomized blocks':'Sequential',changes,fmt(h)+' h','$'+(rate*h).toFixed(2),Math.ceil(h*1.1)+' h']
    })):'Enter nonnegative inputs.'
  }
  for(const k of ['cycle','settle','rate'])$(k).oninput=budget;
  for(const k of Object.keys(rates))$(k).value=rates[k];
  budget();
  function refresh(){
    const runs=D.plans[design],values=entries[design][field],result=analyze(runs,values,design);
    $('example').disabled=values.some(v=>v!==null);
    const {groups,half,df,F,p}=result, points=groups.filter(g=>g.n);
    const x=t=>75+(t-350)*11.6;
    let graph='';
    if(points.length){
      const span=points.flatMap(g=>[g.m-(half||0),g.m+(half||0)]),pad=(Math.max(...span)-Math.min(...span))*.12||1;
      const hi=Math.max(...span)+pad,lo=Math.min(...span)-pad,y=v=>240-210*(v-lo)/(hi-lo);
      graph='<div class="plot">'+plot(hi,lo,groups.map(g=>label(x(g.temp),262,g.temp+'°')).join('')+
        points.map(g=>`<path stroke="#007971" stroke-width="2" d="M${x(g.temp)} ${y(g.m+(half||0))}V${y(g.m-(half||0))}"/><circle cx="${x(g.temp)}" cy="${y(g.m)}" r="5" fill="#007971"/>`).join(''),fields[field]+' · mean by setpoint (°C)')+'</div>';
    }
    $('stat').innerHTML=(synthetic[design].has(field)?badge('Synthetic example · includes any edits',true):'')+graph+table(['°C','n','Mean','Sample SD','95% mean CI'],groups.map(g=>[g.temp,g.n,fmt(g.m),fmt(g.sd),half?fmt(g.m-half)+' – '+fmt(g.m+half):'—']))+
    '<div class="note">'+(df?`Setpoint ANOVA · F(4, ${df}) = ${fmt(F)} · p = ${fmt(p)}. Pointwise intervals use pooled residual variance.`:'ANOVA and intervals require 15 readings with measurable residual variation.')+'</div><small>'+(design?'Period-adjusted additive model.':'Run order and temperature may be confounded.')+' Assumes independent, approximately normal errors with equal variance. Synthetic examples illustrate the calculations only.</small>';
  }
  function sheet(){
    design=+$('plan').value;field=+$('field').value;
    const runs=D.plans[design], values=entries[design][field];
    $('sheet').innerHTML=table(['Run','Wafer','°C','Reading'],runs.map(([i,b,w,t],j)=>[i,w,t,`<input type="number" step="any" aria-label="${w} ${fields[field]}" value="${values[j]??''}">`]));
    $('sheet').querySelectorAll('input').forEach((el,i)=>el.oninput=()=>{
      const v=el.valueAsNumber,valid=Number.isFinite(v)&&(field===2||(field===5?v>=-273.15:v>0));
      el.setCustomValidity(el.value&&!valid?'Outside the supported range':'');el.style.borderColor=el.value&&!valid?'#b33216':'';
      values[i]=valid?v:null;if(values.every(v=>v===null))synthetic[design].delete(field);refresh()
    });refresh()
  }
  $('example').onclick=()=>{
    synthetic[design].add(field);
    entries[design][field]=D.plans[design].map(([i,b,w,t])=>+([110,2.2,-50,32,.22,350][field]+[2,-.04,5,3,-.005,12.5][field]*((t-350)/12.5+[.4,-.25,.05,.15,-.4,.32,-.11][i%7])).toFixed(5));sheet()
  };
  $('export').onclick=()=>csv('wafer-results.csv',[['Run','Period','Wafer','Setpoint C',...fields.map((v,i)=>synthetic[design].has(i)?v+' (synthetic example with edits)':v)],...D.plans[design].map((r,i)=>[...r,...entries[design].map(v=>v[i])])]);
  $('field').onchange=$('plan').onchange=sheet;sheet()
}
const pages=[overview,screening,spc,validation,incidents,doe];
function go(i){
  nav.querySelectorAll('button').forEach((b,j)=>{b.className=j===i?'active':'';b.setAttribute('aria-pressed',j===i)});
  pages[i]();window.scrollTo(0,0);
}
nav.innerHTML=['Overview','Screening','Control charts','Validation','Incidents','DOE planner'].map((v,i)=>`<button onclick="go(${i})">${v}</button>`).join('');
go(0);
