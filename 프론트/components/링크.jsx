"use client";
// 링크 — next/link 를 미리 받기(prefetch) 없이 쓴다. 메인에만 링크가 40개가 넘어, 서버(Lambda)를 한 번에 40번 부르지 않게 한다.
// next.config.mjs 가 "next/link" 를 이 파일로 바꿔 끼우므로 다른 파일은 그대로 둔다.
import 원래링크 from "next/dist/client/link";
export default function 링크(props) { return <원래링크 prefetch={false} {...props} />; }
