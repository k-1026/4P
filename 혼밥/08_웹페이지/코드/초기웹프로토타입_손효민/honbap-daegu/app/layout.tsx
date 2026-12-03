import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "대구 혼밥 지도",
  description: "혼자 가기 편한 대구 식당을 점수로 찾아보세요.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
