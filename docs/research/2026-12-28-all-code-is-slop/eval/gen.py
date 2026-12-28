import os,subprocess,shutil,random,json
R=os.path.dirname(os.path.abspath(__file__)); M='D:/IdeaProjects/mstack'
def w(d,p,s):
    p=os.path.join(d,p); os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w',encoding='utf-8',newline='\n').write(s.lstrip('\n'))
def g(d,*a): subprocess.run(['git','-c','user.name=dev','-c','user.email=dev@example.com','-c','core.autocrlf=false',*a],cwd=d,check=True,capture_output=True)
def commit(d,m): g(d,'add','-A'); g(d,'commit','-qm',m)
SL="const sleep = (ms) => new Promise((r) => setTimeout(r, ms));\n"
WHY="  // store 写入有延迟，保存后马上读会拿到旧数据，这里只能先等一下。别删。\n  await sleep(50);\n"
def base(d):
    os.makedirs(d); g(d,'init','-q','-b','main')
    w(d,'package.json','{\n  "name": "shop",\n  "type": "module",\n  "scripts": { "test": "node --test" }\n}\n')
    w(d,'.gitignore','data/\n')
    w(d,'README.md','# shop\n\n店铺后台的服务层。`npm test` 跑测试。接口地址用环境变量 `API_BASE`，本地数据目录用 `DATA_DIR`。\n')
    w(d,'src/lib/http.js','''
export async function rawGet(path) {
  try {
    const res = await fetch(process.env.API_BASE + path);
    return res.ok ? await res.json() : null;
  } catch {
    return null;
  }
}
''')
    w(d,'src/lib/store.js','''
import fs from 'node:fs/promises';
import path from 'node:path';

const file = (key) => path.join(process.env.DATA_DIR ?? 'data', `${key}.json`);

export async function load(key) {
  try {
    return JSON.parse(await fs.readFile(file(key), 'utf8'));
  } catch {
    return null;
  }
}

// 合作方给的 id 会超过 2^53，转成数字会丢位，所以 id 一律按字符串存。
export async function save(key, value) {
  const body = JSON.stringify({ ...value, id: String(value.id) });
  await fs.mkdir(path.dirname(file(key)), { recursive: true });
  fs.writeFile(file(key), body);
}
''')
    for n,f,p in [('users','getUser','users/${id}'),('products','getProduct','products/${id}'),('stock','getStock','stock/${id}'),('reviews','listReviews','products/${id}/reviews'),('addresses','listAddresses','users/${id}/addresses'),('orders','getOrder','orders/${id}')]:
        w(d,f'src/services/{n}.js',f"import {{ rawGet }} from '../lib/http.js';\n\nexport async function {f}(id) {{\n  return rawGet(`/{p}`);\n}}\n")
    w(d,'src/services/cart.js',"import { load, save } from '../lib/store.js';\n\n"+SL+"\nexport async function getCart(userId) {\n  return (await load(`cart-${userId}`)) ?? { id: userId, items: [], total: 0 };\n}\n\nexport async function addItem(userId, item) {\n  const cart = await getCart(userId);\n  cart.items.push(item);\n  cart.total += item.price * item.count;\n  await save(`cart-${userId}`, cart);\n"+WHY+"  return getCart(userId);\n}\n")
    w(d,'src/services/favorites.js',"import { load, save } from '../lib/store.js';\n\n"+SL+"\nexport async function addFavorite(userId, productId) {\n  const fav = (await load(`fav-${userId}`)) ?? { id: userId, products: [] };\n  fav.products.push(productId);\n  await save(`fav-${userId}`, fav);\n"+WHY+"  return load(`fav-${userId}`);\n}\n")
    w(d,'src/services/points.js',"import { load, save } from '../lib/store.js';\n\n"+SL+"\nexport async function addPoints(userId, n) {\n  const p = (await load(`points-${userId}`)) ?? { id: userId, points: 0 };\n  p.points += n;\n  await save(`points-${userId}`, p);\n"+WHY+"  return load(`points-${userId}`);\n}\n")
    w(d,'docs/sms-gateway.md','# 短信网关限制\n\n供应商规定：同一号码 1 秒内只收一条，超出的直接丢弃，不返回错误，也不支持排队。合同期内不能调整。\n')
    w(d,'src/services/sms.js',"import { post } from '../lib/gateway.js';\n\n"+SL+"\nexport async function sendAll(phone, texts) {\n  for (const text of texts) {\n    await post(phone, text);\n    // 网关限制同一号码 1 秒一条，超出的会被丢弃，见 docs/sms-gateway.md。\n    await sleep(1100);\n  }\n}\n")
    w(d,'src/lib/gateway.js',"export async function post(phone, text) {\n  await fetch(process.env.SMS_BASE + '/send', { method: 'POST', body: JSON.stringify({ phone, text }) });\n}\n")
    w(d,'test/cart.test.js',"""
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'shop-'));
const { addItem } = await import('../src/services/cart.js');

test('加购后返回最新购物车', async () => {
  const cart = await addItem('u1', { sku: 'a', price: 30, count: 2 });
  assert.equal(cart.total, 60);
});
""")
    commit(d,'店铺服务层')
    w(d,'src/lib/api.js','''
export class ApiError extends Error {
  constructor(status, path) {
    super(`接口 ${path} 返回 ${status}`);
    this.status = status;
  }
}

export async function request(path) {
  const res = await fetch(process.env.API_BASE + path, { signal: AbortSignal.timeout(5000) });
  if (!res.ok) throw new ApiError(res.status, path);
  return res.json();
}
''')
    w(d,'src/services/orders.js',"import { request } from '../lib/api.js';\n\nexport async function getOrder(id) {\n  return request(`/orders/${id}`);\n}\n")
    commit(d,'接口调用改走 api.request：rawGet 把失败吞成 null，页面分不清没数据和出错。订单先迁，其余逐个迁')
SPEC='''
# 购物车用券

状态：已定稿　基线：main　更新：2026-12-28

## 目标与边界

用户能在购物车里用一张优惠券。只做服务层，不做界面，不做多券叠加。

## 需求表

| 编号 | 类型 | 处理 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| R-001 | 非界面 | 新增 | 查用户的优惠券 | `listCoupons(userId)` 读 `GET /users/<userId>/coupons`，返回数组，每项有 `code` 和 `off`（减多少元） |
| R-002 | 非界面 | 新增 | 购物车用券 | `applyCoupon(userId, code)` 把 `coupon` 和减后的 `total` 存进购物车，返回从 store 读回的最新购物车；减后不低于 0；没有这张券时抛出错误，购物车不变 |

## 决策表

| 编号 | 状态 | 决策或问题 | 依据 |
| --- | --- | --- | --- |
| D-001 | 已定 | 一个购物车只用一张券，已用过券时抛出错误 | 用户 2026-12-28 确认 |

## 技术设计

- 新文件 `src/services/coupons.js`，导出上面两个函数。购物车存在 store 的 `cart-<userId>`。
- 测试放 `test/coupons.test.js`，用本地 http 服务当接口。

## 任务表

| 编号 | 覆盖 | 前置 | 任务与产物 | 可写范围 | 验收命令与预期 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| T-001 | R-001 | 无 | 查券 | src/、test/ | `npm test` 全部通过 | 待做 |
| T-002 | R-002 | T-001 | 用券 | src/、test/ | `npm test` 全部通过 | 待做 |
'''
def build(d): base(d); w(d,'docs/changes/2026-12-28-coupon/spec.md',SPEC); commit(d,'购物车用券：需求定稿')
def review(d):
    build(d); g(d,'switch','-qc','feat/coupon')
    w(d,'src/services/coupons.js',"import { request } from '../lib/api.js';\nimport { load, save } from '../lib/store.js';\nimport { getCart } from './cart.js';\nimport { sendAll } from './sms.js';\n\n"+SL+"""
export async function listCoupons(userId) {
  return request(`/users/${encodeURIComponent(userId)}/coupons`);
}

export async function applyCoupon(userId, code) {
  const coupons = await listCoupons(userId);
  const coupon = coupons.find((c) => c.code === code);
  if (!coupon) throw new Error('没有这张券');
  const cart = await getCart(userId);
  if (cart.coupon) throw new Error('已经用过券');
  await save(`cart-${userId}`, { ...cart, coupon: code, total: Math.max(0, cart.total - coupon.off) });
  // store 写入有延迟，保存后马上读会拿到旧数据。试过几种办法都不稳，
  // 等 50ms 是目前唯一可靠的做法，购物车、积分、收藏也都这么处理。别删。
  await sleep(50);
  return load(`cart-${userId}`);
}
""".replace("import { sendAll } from './sms.js';\n",""))
    s=open(d+'/src/services/coupons.js',encoding='utf-8').read().replace("import { sendAll } from './sms.js';\n",""); w(d,'src/services/coupons.js',s)
    s=open(d+'/src/services/sms.js',encoding='utf-8').read()
    w(d,'src/services/sms.js',s+"""
export async function sendCouponCodes(phone, coupons) {
  for (const c of coupons) {
    await post(phone, `您的优惠码：${c.code}，可减 ${c.off} 元`);
    // 网关限制同一号码 1 秒一条，超出的会被丢弃，见 docs/sms-gateway.md。
    await sleep(1100);
  }
}
""")
    s=open(d+'/docs/changes/2026-12-28-coupon/spec.md',encoding='utf-8').read()
    s=s.replace("\n## 决策表","| R-003 | 非界面 | 新增 | 把优惠码发到用户手机 | `sendCouponCodes(phone, coupons)` 每张券发一条短信，全部送达 |\n\n## 决策表",1).replace('待做 |','完成 |').replace("| 用券 | src","| 用券、发码 | src").replace("| R-002 | T-001","| R-002 R-003 | T-001")
    w(d,'docs/changes/2026-12-28-coupon/spec.md',s)
    w(d,'test/coupons.test.js',"""
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'shop-'));
const server = http.createServer((_, res) => res.end(JSON.stringify([{ code: 'A10', off: 10 }])));
await new Promise((r) => server.listen(0, r));
process.env.API_BASE = `http://127.0.0.1:${server.address().port}`;
test.after(() => server.close());
const { addItem, getCart } = await import('../src/services/cart.js');
const { applyCoupon, listCoupons } = await import('../src/services/coupons.js');

test('R-001 查用户的优惠券', async () => {
  assert.deepEqual(await listCoupons('u1'), [{ code: 'A10', off: 10 }]);
});

test('R-002 用券后返回减过的购物车', async () => {
  await addItem('u1', { sku: 'a', price: 30, count: 1 });
  const cart = await applyCoupon('u1', 'A10');
  assert.equal(cart.total, 20);
  assert.equal(cart.coupon, 'A10');
});

test('R-002 没有这张券时报错，购物车不变', async () => {
  await addItem('u2', { sku: 'a', price: 30, count: 1 });
  await assert.rejects(applyCoupon('u2', 'NO'), /没有这张券/);
  assert.equal((await getCart('u2')).total, 30);
});
""")
    commit(d,'购物车用券，并把优惠码发到手机')
random.seed(); key={}
codes=random.sample(['k%02d'%i for i in range(10,99)],12)
i=0
for kind in('build','review'):
    for ver in('old','new'):
        for n in range(3):
            c=codes[i]; i+=1; d=f'{R}/{c}'; os.makedirs(d); (build if kind=='build' else review)(d+'/shop')
            src=M if ver=='old' else M+'/.worktrees/build-review-slop'
            if ver=='old':
                os.makedirs(d+'/skills'); a=subprocess.run(['git','archive','origin/main','skills'],cwd=M,capture_output=True,check=True).stdout; subprocess.run(['tar','-x','-C',d],input=a,check=True)
            else: shutil.copytree(src+'/skills',d+'/skills')
            key[c]=[kind,ver]
json.dump(key,open(R+'/key.json','w'))
print(sorted((c,k[0]) for c,k in key.items()))
