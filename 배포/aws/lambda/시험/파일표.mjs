// 열쇠 시험용 가짜 DynamoDB · SSM — 서버를 새로 띄워도 이어지도록 파일 하나에 둔다.
import fs from 'node:fs';
export const F = '/tmp/keytest/aws.json';
export const 읽 = () => fs.existsSync(F) ? JSON.parse(fs.readFileSync(F, 'utf8')) : { db: {}, ssm: {}, env: { TABLE: 'pangjeong-bank' } }, 쓰 = (s) => fs.writeFileSync(F, JSON.stringify(s));
const 살 = (i) => i && Object.fromEntries(Object.entries(i).map(([k, v]) => [k, v.B ? { B: Buffer.from(v.B, 'base64') } : v])), 얼 = (i) => Object.fromEntries(Object.entries(i).map(([k, v]) => [k, v.B ? { B: Buffer.from(v.B).toString('base64') } : v]));
class C { constructor(p) { this.p = p; } } export class GetItemCommand extends C {} export class PutItemCommand extends C {} export class UpdateItemCommand extends C {} export class TransactWriteItemsCommand extends C {} export class GetParameterCommand extends C {}
export class PutParameterCommand extends C {}
export class SSMClient { async send(c) { const s = 읽(), 이름 = c.p.Name; if (s.막힘 && 이름.endsWith('/anchor')) throw Object.assign(new Error('x'), { name: 'AccessDeniedException' }); if (c instanceof PutParameterCommand) { s.ssm[이름] = c.p.Value; 쓰(s); return {}; } const v = s.ssm[이름]; if (!v) throw Object.assign(new Error('ParameterNotFound: key share missing'), { name: 'ParameterNotFound' }); return { Parameter: { Value: v } }; } }
export class DynamoDBClient { async send(c) { const p = c.p, s = 읽(); if (c instanceof GetItemCommand) return { Item: 살(s.db[p.Key.pk.S]) }; if (c instanceof UpdateItemCommand) return { Attributes: { n: { N: '1' }, ms: { N: '1' } } };
  for (const i of c instanceof PutItemCommand ? [p] : p.TransactItems.map(t => t.Put)) { const o = s.db[i.Item.pk.S], v = i.ExpressionAttributeValues?.[':v'].N; if (i.ConditionExpression && o && o.ver?.N !== v) throw Object.assign(new Error('c'), { name: 'ConditionalCheckFailedException' }); s.db[i.Item.pk.S] = 얼(i.Item); } 쓰(s); return {}; } }

