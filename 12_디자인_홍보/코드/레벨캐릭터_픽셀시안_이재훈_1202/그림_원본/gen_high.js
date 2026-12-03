const fs = require('fs');

const OUTLINE = '#2a1a12';

function canvas(food, palette) {
  return { food, palette: { K: OUTLINE, ...palette }, pixels: Array.from({ length: 48 }, () => Array(48).fill('.')) };
}
function px(c, x, y, color) {
  x = Math.round(x); y = Math.round(y);
  if (x >= 0 && x < 48 && y >= 0 && y < 45 && color) c.pixels[y][x] = color;
}
function rect(c, x, y, w, h, color) {
  for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) px(c, xx, yy, color);
}
function ellipse(c, cx, cy, rx, ry, color) {
  for (let y = Math.floor(cy - ry); y <= Math.ceil(cy + ry); y++)
    for (let x = Math.floor(cx - rx); x <= Math.ceil(cx + rx); x++)
      if (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1) px(c, x, y, color);
}
function line(c, x1, y1, x2, y2, color, width = 1) {
  const n = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1));
  for (let i = 0; i <= n; i++) {
    const x = Math.round(x1 + (x2 - x1) * i / Math.max(1, n));
    const y = Math.round(y1 + (y2 - y1) * i / Math.max(1, n));
    for (let yy = -Math.floor(width / 2); yy <= Math.floor(width / 2); yy++)
      for (let xx = -Math.floor(width / 2); xx <= Math.floor(width / 2); xx++) px(c, x + xx, y + yy, color);
  }
}
function outline(c) {
  const src = c.pixels.map(r => r.slice());
  for (let y = 0; y < 45; y++) for (let x = 0; x < 48; x++) {
    if (src[y][x] !== '.') continue;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++)
      if (src[y + dy]?.[x + dx] && src[y + dy][x + dx] !== '.') c.pixels[y][x] = 'K';
  }
}
function ovalDish(c, y, rx, ry, rim, inner, shine) {
  ellipse(c, 24, y, rx, ry, rim);
  ellipse(c, 24, y - 1, rx - 2, ry - 2, inner);
  line(c, 24 - rx + 6, y - 2, 24 - 5, y - ry + 3, shine);
}

const sprites = [];

// Lv.6 — lacquer jubako with three raised glazed eel pieces.
{
  const c = canvas('장어덮밥', { B:'#1c1414', b:'#3a2a2a', R:'#b3261e', W:'#fbfaf5', E:'#7a3a12', H:'#c4702e', G:'#4a2008', S:'#ffffff', P:'#6fae3c', Y:'#d4a640', C:'#c58a4a', Q:'#e8c79a', F:'#e09a5a' });
  rect(c,5,21,38,6,'B'); rect(c,7,23,34,4,'R'); rect(c,8,24,32,3,'W');
  rect(c,5,27,38,15,'B'); rect(c,5,27,1,15,'b');
  rect(c,5,29,38,1,'Y'); rect(c,5,39,38,1,'Y');
  for (const x of [8,19,30]) {
    ellipse(c,x+5,19,5.5,5,'E');
    line(c,x+1,16,x+8,16,'H',2); line(c,x+2,18,x+7,17,'H');
    line(c,x+2,15,x+5,22,'G'); line(c,x+6,15,x+3,22,'G');
    line(c,x+2,17,x+6,16,'S'); line(c,x+3,20,x+7,19,'F');
    px(c,x+3,14,'S'); px(c,x+4,14,'S'); px(c,x+2,19,'P'); px(c,x+8,21,'P');
  }
  line(c,8,24,14,24,'Q'); line(c,22,24,27,24,'Q'); line(c,34,24,39,24,'Q');
  line(c,36,8,46,18,'C'); line(c,38,8,46,16,'C');
  outline(c); sprites.push(c);
}

// Lv.7 — sizzling cast iron steak on a wooden trivet, marbled cut and sides.
{
  const c = canvas('한우 스테이크', { W:'#f7efe1', w:'#d6cbbb', K:'#2a1a12', I:'#24272a', i:'#44484a', S:'#74797a', s:'#a8ada8', G:'#d5a643', g:'#f2cf69', U:'#9e5433', u:'#b97548', T:'#a63342', t:'#db6471', P:'#e0707a', p:'#ffd4ca', L:'#51804b', l:'#87b965', H:'#ffffff', Y:'#ffe9a0', B:'#6d3728', b:'#8f5134', C:'#e6d5b5', c:'#bba57d', V:'#e8e2da' });
  // wooden board
  ellipse(c,24,35,20,5,'B'); ellipse(c,24,34,20,4,'U');
  line(c,9,34,39,34,'u'); line(c,13,36,34,36,'b');
  // skillet body and loop handles
  ellipse(c,24,29,19,9,'K'); ellipse(c,24,28,18,8,'I'); ellipse(c,24,27,15,6,'i');
  line(c,7,27,3,29,'K',3); line(c,41,27,45,29,'K',3);
  ellipse(c,24,26,12,5,'S'); ellipse(c,24,25,10,4,'s');
  line(c,18,17,17,15,'V'); line(c,17,15,18,13,'V'); line(c,18,13,17,11,'H');
  line(c,29,17,30,15,'V'); line(c,30,15,29,13,'V'); line(c,29,13,30,11,'H');
  // Seared steak with a browned crust and three pink-centered slices on the right.
  ellipse(c,20,23,8,5,'K'); ellipse(c,20,22,7,4,'B'); ellipse(c,20,21,5,3,'U');
  line(c,15,21,19,19,'u',2); line(c,19,24,25,21,'b',2); line(c,17,19,20,18,'H');
  for (const [x,y] of [[29,20],[33,21],[37,22]]) {
    line(c,x,y+2,x+3,y+3,'K',4); line(c,x,y+1,x+3,y+2,'U',3);
    line(c,x+1,y+1,x+2,y+1,'P'); px(c,x+1,y,'p');
  }
  // rosemary, garlic and butter
  line(c,14,20,10,14,'L',2); for (let y=15;y<20;y+=2) { line(c,11,y,8,y-2,'l'); line(c,12,y,15,y-2,'L'); }
  ellipse(c,34,25,3,2,'C'); ellipse(c,34,24,2,1,'H');
  ellipse(c,15,28,2,2,'Y'); px(c,15,27,'H'); line(c,14,27,17,28,'H');
  for (const [x,y] of [[8,22],[40,23],[31,17]]) { px(c,x,y,'H'); px(c,x+1,y,'g'); }
  outline(c); sprites.push(c);
}

// Lv.8 — silver platter with a broad crab body, long radiating legs, lemon.
{
  const c = canvas('대게', { S:'#89959b', s:'#c1c9c9', W:'#eef1e9', w:'#d6ddd9', G:'#e8c761', g:'#fff09a', R:'#d94b32', r:'#f0783e', D:'#a93225', O:'#ef8067', o:'#ffb19a', C:'#fff4cd', c:'#f6d84f', L:'#477b48', l:'#8fb55f', H:'#ffffff', B:'#3b5361', b:'#6d8992', P:'#edcdb8', M:'#fff6ee', m:'#f2d6c8' });
  ovalDish(c,34,21,5,'S','W','H'); ellipse(c,24,34,15,2,'s');
  // legs splay outward with segmented tapered red shells
  for (const [x1,y1,x2,y2,x3,y3] of [[18,26,11,21,5,18],[18,28,10,27,4,25],[19,30,11,32,5,34],[20,31,14,36,9,40],[30,26,37,21,43,18],[30,28,38,27,44,25],[29,30,37,33,43,35],[28,31,34,37,39,41]]) {
    line(c,x1,y1,x2,y2,'D',3); line(c,x2,y2,x3,y3,'D',2); line(c,x1,y1,x2,y2,'R',2); line(c,x2,y2,x3,y3,'r');
    px(c,x2,y2,'O');
  }
  line(c,9,27,5,25,'M',2); line(c,10,28,5,26,'m');
  line(c,38,29,43,27,'M',2); line(c,38,30,43,28,'m');
  ellipse(c,24,27,8,7,'D'); ellipse(c,24,26,7,6,'R'); ellipse(c,24,25,6,4,'r');
  // Pale joint highlights make each leg segment read as a crab leg.
  for (const [x,y] of [[11,21],[10,27],[11,32],[14,36],[37,21],[38,27],[37,33],[34,37]]) ellipse(c,x,y,1,1,'P');
  line(c,20,24,27,24,'O',2); px(c,21,25,'H'); px(c,27,26,'o'); line(c,21,23,25,23,'H');
  // lemon wedge and greens
  ellipse(c,12,35,4,3,'G'); ellipse(c,12,35,3,2,'c'); line(c,10,36,14,34,'H');
  line(c,36,34,39,29,'L',2); line(c,38,33,41,31,'l'); line(c,36,32,33,30,'L');
  for (const [x,y] of [[19,23],[28,23],[34,21],[8,29]]) { px(c,x,y,'H'); px(c,x+1,y,'o'); }
  outline(c); sprites.push(c);
}

// Lv.9 — sideways lobster with segmented tail, claws and lemon on gold.
{
  const c = canvas('랍스터', { G:'#d9ae3a', g:'#f2d675', H:'#ffffff', R:'#c8321e', D:'#8e1e10', O:'#e8553a', A:'#a82816', K:'#1c1a18', L:'#f6dd3a', Y:'#e0b020', P:'#5fb04a', M:'#fff4ec', m:'#f2d6c8', V:'#ffe9a0' });
  ellipse(c,24,38,22,6,'G'); ellipse(c,24,38,19,4,'g'); line(c,8,35,20,33,'H');
  const heights=[12,11,10,8,7], starts=[25,29,33,37,41];
  for(let i=0;i<5;i++){const x=starts[i],h=heights[i],top=29-Math.floor(h/2);rect(c,x,top,4,h,'R');rect(c,x,top,4,1,'O');if(i<4)rect(c,x+4,top+1,1,h-1,'D');}
  rect(c,33,25,4,6,'M'); line(c,33,26,36,25,'H'); line(c,34,29,37,28,'m');
  for(const [x,y] of [[46,24],[46,26],[46,29],[46,32],[46,34]]){line(c,44,29,x,y,'R',2);line(c,44,29,x,y,'D');}
  ellipse(c,18,29,8,7,'R'); ellipse(c,17,26,6,3,'O'); px(c,13,26,'K');
  line(c,15,23,20,23,'H'); px(c,16,24,'M');
  line(c,11,25,3,4,'A'); line(c,13,24,9,2,'A');
  line(c,14,32,7,36,'R',2); line(c,18,34,14,40,'R',2);
  ellipse(c,5,32,4,5,'R'); ellipse(c,10,40,4,3,'R');
  line(c,2,32,5,30,'D'); line(c,5,30,8,32,'D'); line(c,7,40,10,38,'D'); line(c,10,38,13,40,'D');
  for(const [x,y] of [[16,36],[19,36],[22,35],[25,35]]) line(c,x,y,x+1,y+2,'A');
  ellipse(c,38,38,3,2,'Y'); ellipse(c,38,38,2,1,'L'); line(c,37,37,38,37,'H'); line(c,38,38,39,38,'H');
  for(const [x,y] of [[34,36],[35,35],[36,36]]) px(c,x,y,'P');
  outline(c); sprites.push(c);
}

// Lv.10 — four rare beef slices with caviar, truffle, gold leaf and microgreens.
{
  const c = canvas('파인다이닝', {
    G:'#c9a227', H:'#f3d77a', g:'#8a6a12', W:'#fbf8f2', I:'#efe9df',
    B:'#6b3418', b:'#8a4a22', R:'#e58f8f', r:'#c9505e', M:'#f6d4d8',
    Y:'#ffd84a', y:'#fff1a8', T:'#2a2320', t:'#4a3f3a',
    C:'#1d1d2a', c:'#3a3a52', S:'#6b1a2e', O:'#e0a33a',
    L:'#5fb04a', l:'#8fd16a', A:'#b87b30', a:'#f0c65a', P:'#9b3d52', p:'#ed8996',
    D:'#713b32', d:'#9b5749', X:'#fffdf8', Q:'#3e1a0c'
  });
  // Broad porcelain plate, with a warm gold rim and shaded lower edge.
  ellipse(c,24,38,22,7,'g'); ellipse(c,24,37,22,6,'G');
  ellipse(c,24,37,19,4.5,'W'); ellipse(c,24,37,14,2.5,'I');
  line(c,7,35,18,33,'H'); line(c,30,33,40,35,'H');
  line(c,8,41,18,43,'g'); line(c,30,43,40,41,'g');
  // Four restrained, diagonal medallions, overlapping slightly like dominoes.
  const starts=[14,19,24,29];
  starts.forEach((sx,i)=>{
    for(let yy=0;yy<9;yy++) for(let xx=0;xx<6;xx++) {
      const x=sx+xx-Math.floor(yy/3), y=25+yy;
      const edge=xx===0||xx===5||yy===0||yy===8;
      px(c,x,y,edge?'B':(xx<=2?'R':'r'));
    }
    for(let xx=1;xx<5;xx++) px(c,sx+xx,25,'b');
    px(c,sx+2-Math.floor(3/3),28,'M');
    if(i%2===0) px(c,sx+4-Math.floor(6/3),31,'M');
  });
  for(const [x,y] of [[18,29],[23,29],[28,29]]) line(c,x,y,x,y+4,'Q',1);
  // One truffle and just two small gold leaf squares.
  ellipse(c,21,29,1.7,1.7,'T'); px(c,20,28,'t');
  for(const [x,y] of [[17,27],[27,27]]) { rect(c,x,y,2,2,'Y'); px(c,x,y,'y'); }
  // Caviar quenelle, sauce dots and delicate microgreens.
  ellipse(c,11,37,2.5,1.5,'C'); px(c,10,36,'c'); px(c,12,37,'c'); px(c,11,36,'Y');
  for(const [x,y,r] of [[36,36,1.3],[39,37,1],[41,38,.7]]) ellipse(c,x,y,r,r,'S');
  for(const [x,y] of [[40,37],[42,39]]) px(c,x,y,'O');
  line(c,30,25,34,19,'L'); line(c,32,22,30,20,'L'); line(c,32,22,34,21,'l');
  // Small glints in the porcelain and on the gold rim.
  for(const [x,y] of [[6,37],[41,37],[18,40],[29,40]]) px(c,x,y,'X');
  outline(c); sprites.push(c);
}

// The cloche shares the plate's 48x48 coordinate system and is emitted separately.
const cloche = canvas('은빛 뚜껑', {
  S:'#f4f6f8', s:'#dde2e8', M:'#b9c1ca', D:'#7d8792', d:'#4f5862',
  W:'#ffffff', G:'#9aa3ad', Y:'#c9a227', K:'#2a1a12', H:'#c9cfd6'
});
// Symmetric half-dome centered on x=23.5, with lighting split left to right.
const domeWidths=[0,1,2,3,4,5,7,9,11,13,14,15,16,16,17,17,17,17,17,17,17,17];
for(let i=0;i<domeWidths.length;i++) {
  const y=11+i, half=domeWidths[i];
  for(let x=24-half;x<=23+half;x++) {
    const color=x<=17?'S':(x<=19?'s':(x<=23?'M':(x<=29?'D':'d')));
    px(cloche,x,y,color);
  }
}
line(cloche,14,16,14,29,'W'); line(cloche,17,14,17,27,'W');
// Rolled lower lip rests at the requested plate height, with a single gold line.
ellipse(cloche,24,34,17,3,'d'); ellipse(cloche,24,34,16,2,'G');
line(cloche,8,33,40,33,'Y'); line(cloche,9,35,39,35,'s');
// Small spherical finial.
ellipse(cloche,23.5,8,2,2,'D'); ellipse(cloche,23.5,7,1,1,'H'); px(cloche,23,6,'W'); px(cloche,24,6,'W');
// The dome and finial are drawn to their exact requested silhouette; keep the crisp edge colors.

function rowsFor(c) { return c.pixels.map(row => row.join('')); }
const out = ["window.SPRITES = window.SPRITES || {};", ''];
sprites.forEach((c, i) => {
  const level = i + 6;
  out.push(`window.SPRITES[${level}] = {`);
  out.push(`  food: ${JSON.stringify(c.food)},`);
  out.push(`  palette: ${JSON.stringify(c.palette, null, 2).replace(/\n/g, '\n  ')},`);
  out.push('  rows: [');
  rowsFor(c).forEach(row => out.push(`    ${JSON.stringify(row)},`));
  out.push('  ]', '};', '');
});
out.push('window.SPRITE_CLOCHE = {');
out.push(`  food: ${JSON.stringify(cloche.food)},`);
out.push(`  palette: ${JSON.stringify(cloche.palette, null, 2).replace(/\n/g, '\n  ')},`);
out.push('  rows: [');
rowsFor(cloche).forEach(row => out.push(`    ${JSON.stringify(row)},`));
out.push('  ]', '};', '');
fs.writeFileSync('sprites_high.js', out.join('\n'), 'utf8');
console.log('Wrote sprites_high.js (Lv.6–10)');
