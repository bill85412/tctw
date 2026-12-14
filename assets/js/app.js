/* 真航線 True Course — 前端互動:Zulu 時鐘、METAR、選單、搜尋、reveal、影片、篩選 */
(function(){
  'use strict';
  function pad(n){return String(n).padStart(2,'0');}

  // Zulu clock
  function tickZulu(){var el=document.getElementById('zulu');if(!el)return;var d=new Date();
    el.textContent=pad(d.getUTCHours())+':'+pad(d.getUTCMinutes())+':'+pad(d.getUTCSeconds())+'Z';}
  tickZulu();setInterval(tickZulu,1000);

  // METAR:RCTP / RCSS 每 15 秒輪流顯示;資料每 15 分鐘更新一次
  // Worker 優先 + 公開代理備援 + 本機快取(失敗顯示最近已知)
  var METAR_IDS=['RCTP','RCSS'];
  var metarStore={};
  var metarIdx=0;
  function metarShow(txt){
    var el=document.getElementById('metar');if(!el||!txt)return;
    if(el.textContent===txt)return;
    el.style.transition='opacity .25s ease';el.style.opacity='0';
    setTimeout(function(){el.textContent=txt;el.title=txt;el.style.opacity='1';},250);
  }
  function metarRender(){
    var avail=METAR_IDS.filter(function(id){return metarStore[id];});
    if(!avail.length)return;
    metarIdx=metarIdx%avail.length;
    metarShow(metarStore[avail[metarIdx]]);
  }
  function metarLoad(id){
    var KEY='tc_metar_'+id.toLowerCase();
    if(!metarStore[id]){try{var c=localStorage.getItem(KEY);if(c){var o=JSON.parse(c);if(o&&o.raw){metarStore[id]=o.raw;metarRender();}}}catch(e){}}
    var target='https://aviationweather.gov/api/data/metar?ids='+id+'&format=raw';var srcs=[];
    if(window.METAR_WORKER){srcs.push(window.METAR_WORKER+(window.METAR_WORKER.indexOf('?')>-1?'&':'?')+'ids='+id);}
    srcs.push('https://api.codetabs.com/v1/proxy/?quest='+encodeURIComponent(target));
    srcs.push('https://api.allorigins.win/raw?url='+encodeURIComponent(target));
    (function attempt(i){if(i>=srcs.length)return;
      fetch(srcs[i],{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.text();})
      .then(function(t){t=(t||'').trim();var line=null;
        t.split(/\r?\n/).forEach(function(s){s=s.trim();if(!line&&s.indexOf(id)>-1)line=s;});
        if(line){metarStore[id]=line;try{localStorage.setItem(KEY,JSON.stringify({raw:line,ts:Date.now()}));}catch(e){}metarRender();}
        else{throw 0;}})
      .catch(function(){attempt(i+1);});})(0);
  }
  function metarLoadAll(){METAR_IDS.forEach(function(id){metarLoad(id);});}
  metarLoadAll();setInterval(metarLoadAll,900000);
  setInterval(function(){metarIdx++;metarRender();},15000);

  // 手機漢堡選單
  var header=document.querySelector('header.nav');
  var menuBtn=document.querySelector('.menutoggle');
  if(menuBtn&&header){menuBtn.addEventListener('click',function(e){
    e.stopPropagation();var open=header.classList.toggle('open');menuBtn.setAttribute('aria-expanded',open?'true':'false');});}

  // 下拉:桌機用 CSS hover;手機/鍵盤點按鈕展開
  Array.prototype.forEach.call(document.querySelectorAll('.navitem.has-menu > .navlink'),function(btn){
    btn.addEventListener('click',function(e){e.stopPropagation();
      var item=btn.parentElement;var isOpen=item.classList.toggle('open');
      btn.setAttribute('aria-expanded',isOpen?'true':'false');
      Array.prototype.forEach.call(document.querySelectorAll('.navitem.has-menu.open'),function(o){if(o!==item){o.classList.remove('open');}});});});
  document.addEventListener('click',function(){Array.prototype.forEach.call(document.querySelectorAll('.navitem.has-menu.open'),function(o){o.classList.remove('open');});});

  // 搜尋
  var sModal=document.getElementById('searchModal'),sOpen=document.getElementById('searchOpen'),
      sClose=document.getElementById('searchClose'),sInput=document.getElementById('searchInput'),
      sResults=document.getElementById('searchResults');
  var idx=null,loading=false;
  function esc(s){return (s||'').replace(/[&<>]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c];});}
  function loadIndex(){if(idx||loading||!window.SEARCH_URL)return;loading=true;
    fetch(window.SEARCH_URL).then(function(r){return r.json();}).then(function(d){idx=d||[];render(sInput?sInput.value:'');}).catch(function(){idx=[];});}
  function render(q){if(!sResults)return;q=(q||'').trim().toLowerCase();
    if(!idx){sResults.innerHTML='<div style="padding:16px 18px;color:#93A6C0;font-family:var(--font-mono);font-size:13px">載入中…</div>';return;}
    var items=idx;if(q){items=idx.filter(function(a){return (a.title+' '+(a.excerpt||'')+' '+(a.category||'')).toLowerCase().indexOf(q)>-1;});}
    items=items.slice(0,12);
    if(!items.length){sResults.innerHTML='<div style="padding:16px 18px;color:#93A6C0;font-family:var(--font-mono);font-size:13px">找不到相關文章</div>';return;}
    sResults.innerHTML=items.map(function(a){return '<a class="sres" href="'+a.url+'"><span class="stag">'+esc((a.category||'').toUpperCase())+'</span><h4>'+esc(a.title)+'</h4>'+(a.excerpt?'<p>'+esc(a.excerpt)+'</p>':'')+'</a>';}).join('');}
  function openSearch(){if(!sModal)return;sModal.hidden=false;document.body.style.overflow='hidden';loadIndex();setTimeout(function(){if(sInput)sInput.focus();},30);}
  function closeSearch(){if(!sModal)return;sModal.hidden=true;document.body.style.overflow='';}
  if(sOpen)sOpen.addEventListener('click',openSearch);
  if(sClose)sClose.addEventListener('click',closeSearch);
  if(sModal)sModal.addEventListener('click',function(e){if(e.target===sModal)closeSearch();});
  if(sInput)sInput.addEventListener('input',function(){render(sInput.value);});
  document.addEventListener('keydown',function(e){
    if((e.key==='/'||((e.metaKey||e.ctrlKey)&&(e.key==='k'||e.key==='K')))&&sModal&&sModal.hidden){e.preventDefault();openSearch();}
    if(e.key==='Escape'&&sModal&&!sModal.hidden){closeSearch();}});

  // reveal on scroll
  var rev=document.querySelectorAll('.reveal');
  if('IntersectionObserver' in window&&rev.length){
    var io=new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting){en.target.classList.add('in');io.unobserve(en.target);}});},{threshold:.08,rootMargin:'0px 0px -40px 0px'});
    Array.prototype.forEach.call(rev,function(el){io.observe(el);});
  }else{Array.prototype.forEach.call(rev,function(el){el.classList.add('in');});}

  // 首頁封面輪播：各主題文章自動輪流，滑鼠移上或聚焦時暫停，可點圓點／箭頭或左右滑動切換
  var car=document.getElementById('tsCarousel');
  if(car){
    var slides=car.querySelectorAll('.ts-slide'),dots=car.querySelectorAll('.ts-dot'),n=slides.length,cur=0,timer=null,DUR=7000,hover=false,focus=false;
    var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    car.style.setProperty('--ts-dur',DUR/1000+'s');
    function show(i){
      cur=(i+n)%n;
      for(var k=0;k<n;k++){var on=k===cur;slides[k].classList.toggle('on',on);
        if(on)slides[k].removeAttribute('aria-hidden');else slides[k].setAttribute('aria-hidden','true');
        if(dots[k]){dots[k].classList.toggle('on',on);if(on)dots[k].setAttribute('aria-selected','true');else dots[k].removeAttribute('aria-selected');}}
      restartBar();schedule();}
    function restartBar(){var d=dots[cur];if(!d)return;var b=d.querySelector('.bar i');if(b){b.style.animation='none';void b.offsetWidth;b.style.animation='';}}
    function schedule(){clearTimeout(timer);timer=null;
      var paused=hover||focus||document.hidden;
      car.classList.toggle('playing',!reduce&&n>1);car.classList.toggle('paused',paused);
      if(n>1&&!reduce&&!paused)timer=setTimeout(function(){show(cur+1);},remain());}
    // 暫停後繼續時，只跑剩下的時間（跟進度條同步）
    var started=Date.now(),left=DUR;
    function remain(){return left;}
    var _show=show;show=function(i){left=DUR;started=Date.now();_show(i);};
    function pause(){if(timer){left=Math.max(300,left-(Date.now()-started));}schedule();}
    function resume(){started=Date.now();schedule();}
    Array.prototype.forEach.call(dots,function(d){d.addEventListener('click',function(){show(+d.getAttribute('data-i'));});});
    Array.prototype.forEach.call(car.querySelectorAll('.ts-arrow'),function(a){a.addEventListener('click',function(){show(cur+(+a.getAttribute('data-dir')));});});
    car.addEventListener('mouseenter',function(){hover=true;pause();});
    car.addEventListener('mouseleave',function(){hover=false;resume();});
    car.addEventListener('focusin',function(e){var kb=true;try{kb=e.target.matches(':focus-visible');}catch(_){}if(kb){focus=true;pause();}});
    car.addEventListener('focusout',function(e){if(focus&&!car.contains(e.relatedTarget)){focus=false;resume();}});
    document.addEventListener('visibilitychange',function(){if(document.hidden)pause();else resume();});
    car.addEventListener('keydown',function(e){if(e.key==='ArrowLeft'){show(cur-1);}else if(e.key==='ArrowRight'){show(cur+1);}});
    var sx=null,sy=null;
    car.addEventListener('touchstart',function(e){var t=e.touches[0];sx=t.clientX;sy=t.clientY;},{passive:true});
    car.addEventListener('touchend',function(e){if(sx===null)return;var t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;sx=null;
      if(Math.abs(dx)>40&&Math.abs(dx)>Math.abs(dy))show(cur+(dx<0?1:-1));},{passive:true});
    show(0);
  }

  // 首頁新聞篩選
  var chips=document.querySelectorAll('#filters .chip');
  if(chips.length){Array.prototype.forEach.call(chips,function(ch){ch.addEventListener('click',function(){
    Array.prototype.forEach.call(chips,function(c){c.classList.remove('on');});ch.classList.add('on');
    var f=ch.getAttribute('data-f');
    Array.prototype.forEach.call(document.querySelectorAll('#newsgrid .card'),function(card){
      card.style.display=(f==='all'||card.getAttribute('data-cat')===f)?'':'none';});});});}

  // 影片:點擊縮圖載入 YouTube
  document.addEventListener('click',function(e){var f=e.target.closest('.video-facade');if(!f)return;
    var id=f.getAttribute('data-id'),ifr=document.createElement('iframe');
    ifr.src='https://www.youtube.com/embed/'+id+'?autoplay=1&rel=0';ifr.title='影片';ifr.setAttribute('frameborder','0');
    ifr.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';ifr.allowFullscreen=true;f.replaceWith(ifr);});
})();
