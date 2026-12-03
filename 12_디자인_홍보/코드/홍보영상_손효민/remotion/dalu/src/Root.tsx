import { Composition } from "remotion";
import { Dallu } from "./Dallu";

export const Root = () => (
  <Composition id="DalluYangnyeong" component={Dallu} width={1080} height={1920} fps={30} durationInFrames={600} />
);
