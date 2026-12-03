import { Composition } from "remotion";
import { Promo, TOTAL } from "./Promo";

export const Root = () => (
  <Composition id="HonbapPromo" component={Promo} width={1080} height={1920} fps={30} durationInFrames={TOTAL} />
);
