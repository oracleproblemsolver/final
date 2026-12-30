const S = globalThis.__S ??= new Map();
class C { constructor(p) { this.p = p; } } export class GetItemCommand extends C {} export class PutItemCommand extends C {} export class UpdateItemCommand extends C {} export class TransactWriteItemsCommand extends C {}
const 막힘 = (p) => { const o = S.get(p.Item.pk.S), v = p.ExpressionAttributeValues?.[':v'].N; return p.ConditionExpression && o && !(v !== undefined && o.ver.N === v); }, 틀림 = (n, x) => Object.assign(new Error('c'), { name: n, ...x });
export class DynamoDBClient { async send(c) { const p = c.p;
  if (c instanceof GetItemCommand) return { Item: S.get(p.Key.pk.S) };
  if (c instanceof PutItemCommand) { if (막힘(p)) throw 틀림('ConditionalCheckFailedException'); S.set(p.Item.pk.S, p.Item); return {}; }
  if (c instanceof TransactWriteItemsCommand) { const x = p.TransactItems.map((i) => i.Put); if (x.some(막힘)) throw 틀림('TransactionCanceledException', { CancellationReasons: x.map((i) => ({ Code: 막힘(i) ? 'ConditionalCheckFailed' : 'None' })) }); for (const i of x) S.set(i.Item.pk.S, i.Item); return {}; }
  const k = p.Key.pk.S, o = S.get(k) || { n: { N: '0' }, ms: { N: '0' } };
  if (p.ExpressionAttributeValues[':a']) { const x = +(o.ai?.N || 0); if (x >= +p.ExpressionAttributeValues[':m'].N) throw 틀림('ConditionalCheckFailedException'); S.set(k, { ...o, ai: { N: String(x + 1) } }); return {}; }
  const a = { ...o, n: { N: String(+o.n.N + +p.ExpressionAttributeValues[':n'].N) }, ms: { N: String(+o.ms.N + +p.ExpressionAttributeValues[':m'].N) } }; S.set(k, a); return { Attributes: a }; } }
