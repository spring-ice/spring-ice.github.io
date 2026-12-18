(function(){
var langBtn=document.getElementById('lang-toggle');
function setLang(l){
document.documentElement.lang=(l==='en')?'en':'zh-CN';
document.querySelectorAll('[data-zh]').forEach(function(el){el.textContent=(l==='en')?el.dataset.en:el.dataset.zh;});
document.title='SpringIce';
langBtn.textContent=(l==='en')?'中文':'EN';
document.title=(l==='en')?'SpringIce':'SpringIce';if(window.__langManual){try{localStorage.setItem('springice-lang',l);}catch(e){}}
}
var saved=null;try{saved=localStorage.getItem('springice-lang');}catch(e){}
setLang(saved||((navigator.language||'').toLowerCase().indexOf('zh')===0?'zh':'en'));
langBtn.addEventListener('click',function(){window.__langManual=true;setLang(document.documentElement.lang==='en'?'zh':'en');});

var phrases={zh:['博客引擎','Cloudflare 优选加速','独立图床','零服务器 · 全托管'],en:['Blog engine','Cloudflare preferred-IP','Image hosting','Zero servers · All on GitHub']};
var pi=0,ci=0,del=false,typingEl=document.getElementById('typing');
function typeTick(){
  var lang=document.documentElement.lang==='en'?'en':'zh';
  var word=phrases[lang][pi%phrases[lang].length];
  typingEl.textContent=word.slice(0,ci);
  if(!del){ci++;if(ci>word.length){del=true;setTimeout(typeTick,1600);return;}}
  else{ci--;if(ci===0){del=false;pi++;}}
  setTimeout(typeTick,del?38:95);
}
if(typingEl&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches)typeTick();
else if(typingEl)typingEl.textContent=phrases.zh[0];
var themeBtn=document.getElementById('theme-toggle');
var order=['auto','light','dark'];var icons={auto:'◐',light:'☀',dark:'☾'};
function currentTheme(){var t=null;try{t=localStorage.getItem('springice-theme');}catch(e){}return (t==='light'||t==='dark')?t:'auto';}
function applyTheme(t){
if(t==='auto'){document.documentElement.removeAttribute('data-theme');try{localStorage.removeItem('springice-theme');}catch(e){}}
else{document.documentElement.dataset.theme=t;try{localStorage.setItem('springice-theme',t);}catch(e){}}
themeBtn.textContent=icons[t];themeBtn.title=t;
}
applyTheme(currentTheme());
themeBtn.addEventListener('click',function(){var i=order.indexOf(currentTheme());applyTheme(order[(i+1)%order.length]);});
/* Starfield / ice-crystal particles, Astro Sphere inspired */
var canvas=document.getElementById('stars'),ctx=canvas.getContext('2d');
var reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
var stars=[],W=0,H=0,raf=null;
function isDark(){var t=document.documentElement.dataset.theme;if(t)return t==='dark';return window.matchMedia('(prefers-color-scheme: dark)').matches;}
function resize(){
W=canvas.width=window.innerWidth;H=canvas.height=window.innerHeight;
var n=Math.min(160,Math.floor(W*H/11000));stars=[];
for(var i=0;i<n;i++)stars.push({x:Math.random()*W,y:Math.random()*H,r:Math.random()*1.4+.3,p:Math.random()*Math.PI*2,s:.4+Math.random()*.9,v:.02+Math.random()*.08});
}
function draw(t){
ctx.clearRect(0,0,W,H);
var dark=isDark();
for(var i=0;i<stars.length;i++){var st=stars[i];
var a=.25+.55*Math.abs(Math.sin(t*.0006*st.s+st.p));
ctx.beginPath();ctx.arc(st.x,st.y,st.r,0,Math.PI*2);
ctx.fillStyle=dark?('rgba(180,225,255,'+a+')'):('rgba(2,119,189,'+(a*.55)+')');
ctx.fill();
if(!reduced){st.y+=st.v;if(st.y>H+2){st.y=-2;st.x=Math.random()*W;}}
}
if(!reduced&&!document.hidden)raf=requestAnimationFrame(draw);
}
resize();draw(0);
window.addEventListener('resize',function(){resize();if(reduced)draw(0);});
document.addEventListener('visibilitychange',function(){if(!document.hidden&&!reduced){cancelAnimationFrame(raf);raf=requestAnimationFrame(draw);}});
new MutationObserver(function(){if(reduced)draw(0);}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
})();
