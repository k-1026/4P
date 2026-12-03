const fs = require('fs');
const W=48,H=48, OUT='#2a1a12';
class Art {
  constructor(p){this.p=p;this.rev=Object.fromEntries(Object.entries(p).map(([k,v])=>[v,k]));this.a=Array.from({length:H},()=>Array(W).fill('.'));}
  px(x,y,c){x=Math.round(x);y=Math.round(y);if(x>=0&&x<W&&y>=0&&y<H)this.a[y][x]=this.rev[c]||c;}
  rect(x,y,w,h,c,stroke){for(let j=y;j<y+h;j++)for(let i=x;i<x+w;i++)this.px(i,j,c);if(stroke){this.line(x,y,x+w-1,y,OUT);this.line(x,y+h-1,x+w-1,y+h-1,OUT);this.line(x,y,x,y+h-1,OUT);this.line(x+w-1,y,x+w-1,y+h-1,OUT);}}
  line(x0,y0,x1,y1,c){x0=Math.round(x0);y0=Math.round(y0);x1=Math.round(x1);y1=Math.round(y1);let dx=Math.abs(x1-x0),sx=x0<x1?1:-1,dy=-Math.abs(y1-y0),sy=y0<y1?1:-1,e=dx+dy;for(;;){this.px(x0,y0,c);if(x0===x1&&y0===y1)break;let q=2*e;if(q>=dy){e+=dy;x0+=sx}if(q<=dx){e+=dx;y0+=sy}}}
  poly(pts,c,stroke=OUT){let minX=Math.min(...pts.map(p=>p[0])),maxX=Math.max(...pts.map(p=>p[0])),minY=Math.min(...pts.map(p=>p[1])),maxY=Math.max(...pts.map(p=>p[1]));for(let y=minY;y<=maxY;y++)for(let x=minX;x<=maxX;x++){let inside=false;for(let i=0,j=pts.length-1;i<pts.length;j=i++){let [xi,yi]=pts[i],[xj,yj]=pts[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)inside=!inside;}if(inside)this.px(x,y,c)}if(stroke)for(let i=0;i<pts.length;i++)this.line(...pts[i],...pts[(i+1)%pts.length],stroke);}
  ellipse(cx,cy,rx,ry,c,stroke=OUT){for(let y=cy-ry;y<=cy+ry;y++)for(let x=cx-rx;x<=cx+rx;x++)if(((x-cx)/rx)**2+((y-cy)/ry)**2<=1)this.px(x,y,c);if(stroke){for(let t=0;t<360;t++){let a=t*Math.PI/180;this.px(cx+rx*Math.cos(a),cy+ry*Math.sin(a),stroke)}}}
  rows(){return this.a.map(r=>r.join(''));}
  outline(){let src=this.a.map(r=>r.slice());for(let y=0;y<H;y++)for(let x=0;x<W;x++){if(src[y][x]==='.')continue;if([[1,0],[-1,0],[0,1],[0,-1]].some(([dx,dy])=>!src[y+dy]?.[x+dx]||src[y+dy][x+dx]==='.'))this.px(x,y,OUT)}}
}
const specs=[];
{
 let p={K:OUT,N:'#171512',D:'#17452f',W:'#fbfaf5',G:'#dedbd2',R:'#bf4c36'};let a=new Art(p);
 // Rounded rice triangle, broad base, with nori wrapped over its lower half.
 a.poly([[24,5],[30,6],[35,11],[40,18],[44,26],[44,34],[40,41],[8,41],[4,34],[4,26],[8,18],[13,11],[18,6]],'#fbfaf5');
 a.line(14,14,18,10,'#fbfaf5');a.line(15,14,19,10,'#fbfaf5');
 for(const [x,y] of [[18,17],[28,15],[34,20],[11,24],[23,25],[37,29],[17,32],[30,35]])a.px(x,y,'#dedbd2');
 // Dark green nori wraps the bottom half and carries one red convenience-store band.
 a.poly([[5,27],[10,23],[16,24],[21,27],[27,27],[33,24],[38,23],[43,27],[42,35],[38,40],[10,40],[6,35]],'#17452f');
 a.poly([[7,28],[11,25],[17,26],[22,29],[27,29],[32,26],[37,25],[41,28],[40,35],[37,38],[11,38],[8,35]],'#171512',null);
 a.rect(6,31,36,3,'#bf4c36',null);
 specs.push([1,'삼각김밥',a,p]);
}
{
 let p={K:OUT,N:'#28221d',S:'#b9b7b0',G:'#e7e3d9',W:'#fbfaf5',R:'#bd6242',C:'#f1c66c',L:'#67824a',D:'#75432d'};let a=new Art(p);
 a.poly([[5,29],[8,20],[13,16],[35,16],[40,20],[43,29],[41,36],[37,40],[11,40],[7,36]],'#b9b7b0');a.poly([[7,29],[10,21],[14,18],[34,18],[38,21],[41,29],[39,34],[36,37],[12,37],[9,34]],'#e7e3d9');
 // Four large, clearly layered kimbap cross sections.
 for(const [x,y] of [[12,25],[24,24],[36,25]]){a.ellipse(x,y,6,6,'#28221d');a.ellipse(x,y,4,4,'#fbfaf5');a.ellipse(x-1,y,1,1,'#bd6242',null);a.px(x+1,y-1,'#f1c66c');a.px(x,y+1,'#67824a');}
 for(const [x,y] of [[18,34],[30,34]]){a.ellipse(x,y,6,6,'#28221d');a.ellipse(x,y,4,4,'#fbfaf5');a.ellipse(x-1,y,1,1,'#bd6242',null);a.px(x+1,y-1,'#f1c66c');a.px(x,y+1,'#67824a');}specs.push([2,'김밥',a,p]);
}
{
 let p={K:OUT,N:'#6e3024',B:'#a94e35',C:'#d2402a',M:'#f1d9cc',E:'#d9a88f',L:'#5cbf4a',H:'#9be07a',G:'#e8e2da',W:'#fffaf0',Q:'#ff7a5a',R:'#f3e6cc',D:'#b85b3b',T:'#fffdf6'};let a=new Art(p);
 // Steam sits close to a larger, warm glazed earthenware bowl.
 for(const [x,y] of [[15,11],[23,10],[31,11]]){a.line(x,y+3,x-1,y+1,'#e8e2da');a.line(x-1,y+1,x,y-1,'#fffaf0');a.line(x,y-1,x+1,y-3,'#e8e2da');}
 a.ellipse(24,32,22,11,'#6e3024');a.ellipse(24,30,21,10,'#a94e35');a.ellipse(24,27,20,8,'#f3e6cc');
 // Milky broth, scattered oil glints and five overlapping pork slices.
 for(const [x,y] of [[10,26],[17,24],[25,26],[33,24],[39,27],[14,29],[29,29]])a.px(x,y,'#fffaf0');
 for(const [x,y] of [[10,25],[15,25],[20,26],[25,24],[30,26]]){a.poly([[x,y+1],[x+1,y-1],[x+5,y-1],[x+7,y+1],[x+6,y+3],[x+1,y+3]],'#f1d9cc','#d9a88f');a.line(x+1,y,x+4,y,'#fffdf6');}
 for(const [x,y] of [[11,22],[15,23],[19,22],[24,23],[28,22],[33,23],[37,22],[13,27],[22,27],[31,27],[36,28]]){a.px(x,y,'#5cbf4a');if((x+y)%2===0)a.px(x+1,y-1,'#9be07a');}
 a.ellipse(30,24,4,2,'#d2402a');a.px(29,23,'#ff7a5a');a.line(28,24,31,23,'#ff7a5a');
 a.line(7,31,10,32,'#d99236');a.line(7,31,12,33,'#f1d9cc');specs.push([3,'돼지국밥',a,p]);
}
{
 let p={K:OUT,W:'#ffffff',G:'#d8d2ca',N:'#2a1a12',B:'#e0a040',T:'#f6cf6e',C:'#fff0b0',L:'#9bcf60',R:'#713615',D:'#bd6b24',A:'#e5f3b8',M:'#f8e6da',U:'#f2cfc0',Y:'#f6d34b',H:'#fff8e8'};let a=new Art(p);
 // Bright plate has a crisp warm outline and a distinct single edge ring.
 a.ellipse(24,34,23,9,'#d8d2ca',null);a.ellipse(24,34,21,8,'#ffffff',null);a.ellipse(24,34,20,7,'#ffffff','#d8d2ca');
 // Fresh cabbage is fuller and marked with pale veins.
 a.ellipse(11,29,9,7,'#e5f3b8');a.ellipse(14,28,7,6,'#9bcf60',null);a.ellipse(11,28,7,6,'#e5f3b8',null);
 for(const [x,y] of [[5,27],[8,25],[11,26],[14,25],[7,30],[11,29],[14,31],[9,33]]){a.line(x,y,x+3,y-2,'#ffffff');a.line(x+1,y-1,x+1,y+1,'#9bcf60');}
 // Thick golden cutlet with juicy cut face; crust grains fill the surface.
 a.poly([[16,23],[18,19],[40,19],[43,22],[43,31],[40,34],[18,34],[15,31]],'#e0a040');
 a.poly([[17,30],[19,28],[40,28],[42,30],[40,33],[18,33]],'#f8e6da','#bd6b24');a.line(20,30,39,30,'#f2cfc0');a.line(20,32,38,32,'#f2cfc0');
 for(const [x,y,c] of [[18,22,'#fff0b0'],[21,21,'#f6cf6e'],[24,23,'#fff0b0'],[28,20,'#f6cf6e'],[32,22,'#fff0b0'],[36,20,'#f6cf6e'],[40,22,'#fff0b0'],[19,25,'#f6cf6e'],[23,26,'#fff0b0'],[28,24,'#f6cf6e'],[34,26,'#fff0b0'],[39,25,'#f6cf6e'],[20,28,'#fff0b0'],[26,27,'#f6cf6e'],[33,28,'#fff0b0'],[40,30,'#f6cf6e'],[18,31,'#f6cf6e'],[24,32,'#fff0b0'],[30,32,'#f6cf6e'],[36,32,'#fff0b0']])a.px(x,y,c);
 // Zigzag sauce with highlights, plus a visible sliced edge.
 for(const [x,y] of [[18,21],[24,20],[30,21],[36,20]]){a.line(x,y,x+3,y+1,'#713615');a.line(x+3,y+1,x+6,y,'#713615');a.px(x+1,y,'#fff8e8');}
 a.rect(39,38,2,1,'#f6d34b');
 specs.push([4,'돈가스 정식',a,p]);
}
{
 let p={K:OUT,D:'#94683a',B:'#c99a5e',T:'#e0b77c',W:'#fbfaf5',O:'#f2894a',R:'#c8283a',S:'#f6cf3a',N:'#1f2a22',G:'#ece6d8',L:'#8cc04a',P:'#ffd6b8',H:'#e65a66',Q:'#f39a6b',E:'#ffffff',C:'#d9412b',I:'#f4b7c0',V:'#b5854c',F:'#fff1dc',J:'#a91e32',A:'#f7a24e',Y:'#e0a020'};let a=new Art(p);
 // Wooden serving board and two low feet.
 a.rect(3,34,42,6,'#c99a5e');a.line(4,34,44,34,'#e0b77c');a.line(4,37,43,37,'#b5854c');a.line(4,39,43,39,'#b5854c');a.rect(7,40,4,3,'#94683a');a.rect(40,40,4,3,'#94683a');
 // Four nigiri sit directly on the board top (y=34).
 for(const x of [5,15,25,35]){a.rect(x,28,9,5,'#fbfaf5');a.px(x,33,'#fbfaf5');a.px(x+8,33,'#fbfaf5');for(const [dx,dy] of [[2,29],[5,30],[3,32],[7,31]])a.px(x+dx,dy,'#ece6d8');}
 // Salmon, rounded topping and three pale diagonal stripes.
 a.poly([[6,28],[6,24],[8,22],[11,22],[13,24],[13,28]],'#f2894a');a.line(7,27,9,24,'#ffd6b8');a.line(9,28,11,25,'#ffd6b8');a.line(11,27,12,25,'#ffd6b8');a.line(8,23,11,22,'#fff1dc');
 // Tuna with a thin highlight across its top.
 a.poly([[16,28],[16,24],[18,22],[21,22],[23,24],[23,28]],'#c8283a');a.line(17,23,22,23,'#e65a66');a.line(18,25,21,25,'#d9412b');
 // Shrimp with alternating bands and a red tail protruding beside the rice.
 a.poly([[26,28],[26,24],[28,22],[31,22],[33,24],[33,28]],'#f39a6b');a.line(27,24,32,24,'#ffffff');a.line(26,26,33,26,'#ffffff');a.line(29,23,31,23,'#fff1dc');a.rect(33,25,2,3,'#d9412b');
 // Egg topping and nori band wrap across topping and rice.
 a.poly([[36,28],[36,24],[38,22],[41,22],[43,24],[43,28]],'#f6cf3a');a.line(37,25,42,25,'#e0a020');a.px(40,23,'#e0a020');a.rect(38,22,2,11,'#1f2a22');
 a.ellipse(5,32,1,1,'#8cc04a');a.ellipse(5,31,2,1,'#8cc04a',null);a.ellipse(43,32,1,1,'#f4b7c0');a.ellipse(44,31,1,1,'#f4b7c0',null);
 a.outline();specs.push([5,'모둠 초밥',a,p]);
}
let out='window.SPRITES = window.SPRITES || {};\n';
for(const [lv,food,art,palette] of specs){out+=`window.SPRITES[${lv}] = {\n  food: '${food}',\n  palette: ${JSON.stringify(palette)},\n  rows: [\n${art.rows().map(r=>'    '+JSON.stringify(r)).join(',\n')}\n  ]\n};\n`;}
fs.writeFileSync('sprites_low.js',out,'utf8');
