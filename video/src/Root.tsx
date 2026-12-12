import {Composition} from 'remotion';
import {Coordination, DURATION} from './Coordination';

export const RemotionRoot = () => (
  <Composition
    id="Coordination"
    component={Coordination}
    durationInFrames={DURATION}
    fps={30}
    width={1080}
    height={1350}
  />
);
