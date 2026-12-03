import Explorer from "./Explorer";
import { places, AREAS, CATEGORIES } from "@/lib/score";

export default function Home() {
  return (
    <main>
      <header className="top">
        <h1>대구 혼밥 지도</h1>
        <p>
          혼자 가기 편한 식당을 점수로 찾아요. 점수는 메뉴 구조·영업시간으로 계산한
          <b> 추정값</b>이며 가격 정보는 아직 반영되지 않았습니다.
        </p>
      </header>
      <Explorer places={places} areas={AREAS} categories={CATEGORIES} />
    </main>
  );
}
