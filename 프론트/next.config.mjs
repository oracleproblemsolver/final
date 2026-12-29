import { fileURLToPath } from "node:url";
/** @type {import('next').NextConfig} */
// 렌더링: 정적 생성(SSG). output:'export' → 순수 정적 파일(out/)로 빌드돼 어디든(파이썬 백엔드 포함) 서빙된다.
// 판정 데이터는 빌드 타임에 JSON import 로 주입하므로 런타임 fetch 가 없다 (백엔드 부하 0).
const nextConfig = {
  output: "export",
  images: { unoptimized: true },
  trailingSlash: true,
  webpack: (c, { webpack }) => { c.plugins.push(new webpack.NormalModuleReplacementPlugin(/^next\/link$/, fileURLToPath(new URL("./components/링크.jsx", import.meta.url)))); return c; },
};
export default nextConfig;
