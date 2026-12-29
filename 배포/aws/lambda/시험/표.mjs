const S = globalThis.__S ??= new Map();
class C { constructor(p) { this.p = p; } } export class GetItemCommand extends C {} export class PutItemCommand extends C {} export class UpdateItemCommand extends C {}
export class DynamoDBClient { async send(c) { const p = c.p;
  if (c instanceof GetItemCommand) return { Item: S.get(p.Key.pk.S) };
  if (c instanceof PutItemCommand) { const o = S.get(p.Item.pk.S), v = p.ExpressionAttributeValues?.[':v'].N;
    if (o && !(v !== undefined && o.ver.N === v)) { const e = new Error('c'); e.name = 'ConditionalCheckFailedException'; throw e; } S.set(p.Item.pk.S, p.Item); return {}; }
  const k = p.Key.pk.S, o = S.get(k) || { n: { N: '0' }, ms: { N: '0' } }; const a = { n: { N: String(+o.n.N + +p.ExpressionAttributeValues[':n'].N) }, ms: { N: String(+o.ms.N + +p.ExpressionAttributeValues[':m'].N) } }; S.set(k, a); return { Attributes: a }; } }
