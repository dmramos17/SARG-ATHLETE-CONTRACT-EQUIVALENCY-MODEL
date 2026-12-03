'use strict';
let scheduleEpoch=0;
(async()=>{
 try{
  const response=await fetch('/api/offers/catalog');if(!response.ok)throw new Error('Could not load teams.');
  const data=await response.json();
  for(const team of data.teams.NFL){const option=document.createElement('option');option.value=team.id;option.textContent=team.name;document.getElementById('schedule-team').append(option);document.getElementById('schedule-comparison-team').append(option.cloneNode(true));}
  for(const state of data.states){const option=document.createElement('option');option.value=state.code;option.textContent=state.name;document.getElementById('schedule-residence').append(option);}
  document.getElementById('schedule-team').value='NFL_BUF';document.getElementById('schedule-comparison-team').value='NFL_MIA';document.getElementById('schedule-residence').value='NY';
  document.getElementById('schedule-status').textContent='Ready. Choose teams and a residence mode, then compare.';
 }catch(error){document.getElementById('schedule-status').textContent=error.message;}
})();
function scheduleText(parent,tag,value,className){const node=document.createElement(tag);node.textContent=value;if(className)node.className=className;parent.append(node);return node;}
const scheduleMoney=value=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(value);
for(const id of ['schedule-team','schedule-comparison-team','schedule-mode','schedule-template','schedule-residence-mode','schedule-residence'])document.getElementById(id).addEventListener('input',()=>{scheduleEpoch++;document.getElementById('schedule-results').replaceChildren();document.getElementById('schedule-status').textContent='Inputs changed. Compare again to update the results.';document.getElementById('schedule-run').disabled=false;});
document.getElementById('schedule-form').addEventListener('submit',async event=>{
 event.preventDefault();const epoch=++scheduleEpoch;
 const status=document.getElementById('schedule-status'),root=document.getElementById('schedule-results'),button=document.getElementById('schedule-run');root.replaceChildren();button.disabled=true;status.textContent='Comparing work calendars…';
 try{
  const query=new URLSearchParams({schedule_mode:document.getElementById('schedule-mode').value,template:document.getElementById('schedule-template').value,residence_mode:document.getElementById('schedule-residence-mode').value,team:document.getElementById('schedule-team').value,comparison_team:document.getElementById('schedule-comparison-team').value,year:2026,residence:document.getElementById('schedule-residence').value,salary:10000000});
  const response=await fetch('/api/schedule-comparison?'+query);const out=await response.json();if(epoch!==scheduleEpoch)return;if(!response.ok)throw new Error(out.error||'Comparison unavailable.');
  const [a,b]=out.results;
  if(out.schedule_mode==='shared'){
   const fixtures=scheduleText(root,'details','');scheduleText(fixtures,'summary','Shared away games');
   for(const game of out.away_games)scheduleText(fixtures,'p',game.date+' · at '+game.opponent+' · '+(game.city||game.state||'Outside U.S. states'));
  }
  scheduleText(root,'h2',a.annual[0].year+' calendars · '+(out.residence_mode==='team'?'Team-based residences':a.residence_name+' shared residence'));
  scheduleText(root,'p',b.team.name+' schedule: '+scheduleMoney(Math.abs(out.difference))+(out.difference>=0?' more':' less')+' estimated take-home than the '+a.team.name+' schedule.');
  const matchup=scheduleText(root,'div','','compare-matchup');
  for(const [index,result] of [a,b].entries()){
   const card=scheduleText(matchup,'article','','matchup-card');card.setAttribute('aria-label',result.team.name+' schedule comparison');
   card.style.setProperty('--player-accent',teamColors[result.team.code]||'#39698d');
   const hero=scheduleText(card,'div','','matchup-hero');
   const badge=scheduleText(hero,'div','','matchup-team-badge');scheduleText(badge,'span',result.team.code,'matchup-initials');
   const logo=document.createElement('img');logo.src=result.team.logo_url;logo.alt=result.team.name+' logo';logo.className='matchup-logo';logo.addEventListener('error',()=>logo.remove(),{once:true});badge.append(logo);
   scheduleText(hero,'span',index===0?'SCHEDULE 01':'SCHEDULE 02','matchup-side');
   const identity=scheduleText(hero,'div','','matchup-identity');scheduleText(identity,'p',result.annual[0].year+(out.schedule_mode==='shared'?' · shared away template':' work calendar'),'matchup-team');scheduleText(identity,'h3',result.team.name);scheduleText(identity,'p',result.residence_name+(out.residence_mode==='team'?' · team-based residence':' · shared residence'),'matchup-residence');
   const emblem=document.createElement('img');emblem.src=result.team.logo_url;emblem.alt='';emblem.className='matchup-emblem';emblem.addEventListener('error',()=>emblem.remove(),{once:true});hero.append(emblem);
   scheduleText(card,'p','Same annual salary · fixed 2026 tax rules','matchup-coverage');
   const metrics=scheduleText(card,'dl','','matchup-metrics');
   for(const [label,key,kind] of [['Annual salary','gross','headline'],['Estimated take-home','remaining','take-home'],['Estimated U.S. taxes','total_tax','tax'],['Federal','federal','detail'],['Payroll','payroll','detail'],['State','state','detail'],['Selected local','local','detail'],['Take-home percentage','take_home_percentage','percent']]){
    const row=scheduleText(metrics,'div','','matchup-metric '+kind);scheduleText(row,'dt',label);scheduleText(row,'dd',key==='take_home_percentage'?result[key].toFixed(1)+'%':scheduleMoney(result[key]));
    if(key==='take_home_percentage'){const track=scheduleText(row,'div','','take-home-track');track.setAttribute('role','img');track.setAttribute('aria-label',result[key].toFixed(1)+' percent take-home');const bar=scheduleText(track,'span','');bar.style.width=Math.max(0,Math.min(100,result[key]))+'%';}
   }
  }
  scheduleText(root,'h3','Work-location allocation');
  const allocations=scheduleText(root,'div','');allocations.className='table-wrap';const days=scheduleText(allocations,'table','');const h=scheduleText(scheduleText(days,'thead',''),'tr','');for(const label of ['Work location',a.team.name+' modeled days',b.team.name+' modeled days'])scheduleText(h,'th',label).scope='col';const db=scheduleText(days,'tbody','');
  const ar=a.annual[0],br=b.annual[0];
  for(const state of [...new Set([...Object.keys(ar.state_days),...Object.keys(br.state_days)])].sort()){const row=scheduleText(db,'tr','');scheduleText(row,'th',state).scope='row';scheduleText(row,'td',(ar.state_days[state]||0).toFixed(1));scheduleText(row,'td',(br.state_days[state]||0).toFixed(1));}
  for(const [label,key] of [['Outside U.S. states','foreign_days'],['Total duty days','duty_days']]){const row=scheduleText(db,'tr','');scheduleText(row,'th',label);scheduleText(row,'td',ar[key].toFixed(1));scheduleText(row,'td',br[key].toFixed(1));}
  const details=scheduleText(root,'details','');scheduleText(details,'summary','Tax calculation sources');for(const source of a.sources){const p=scheduleText(details,'p','');const link=scheduleText(p,'a',source.state+' · '+source.status);link.href=source.source;link.target='_blank';link.rel='noopener noreferrer';}
  status.textContent='';
 }catch(error){if(epoch===scheduleEpoch)status.textContent=error.message;}
 finally{if(epoch===scheduleEpoch)button.disabled=false;}
});

document.getElementById('schedule-residence-mode').addEventListener('change',()=>{document.getElementById('schedule-shared-residence').hidden=document.getElementById('schedule-residence-mode').value!=='same';});

document.getElementById('schedule-mode').addEventListener('change',()=>{document.getElementById('schedule-template-control').hidden=document.getElementById('schedule-mode').value!=='shared';});
