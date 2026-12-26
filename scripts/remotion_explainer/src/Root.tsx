import React from 'react';
import { Composition } from 'remotion';
import { ExplainerComposition, ExplainerProps } from './ExplainerComposition';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ExplainerScene"
      component={ExplainerComposition}
      durationInFrames={144}
      fps={24}
      width={960}
      height={540}
      defaultProps={{
        sceneId: 'scene_1',
        title: 'How a Helicopter Flies',
        categoryLabel: 'SCIENTIFIC FACTS',
        rigType: 'helicopter_lift',
        keyLabels: ['MAIN ROTOR LIFT', 'ANTI-TORQUE'],
        cameraAngle: 'wide establishing',
        lensMm: 35,
      } satisfies ExplainerProps}
      calculateMetadata={({ props }) => {
        const p = props as ExplainerProps & { durationSec?: number; width?: number; height?: number };
        const dur = Number(p.durationSec || 6);
        return {
          durationInFrames: Math.max(24, Math.round(dur * 24)),
          fps: 24,
          width: Number(p.width || 960),
          height: Number(p.height || 540),
        };
      }}
    />
  );
};
