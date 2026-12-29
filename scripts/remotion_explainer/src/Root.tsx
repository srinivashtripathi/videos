import React from 'react';
import { Composition } from 'remotion';
import { ExplainerComposition, ExplainerProps } from './ExplainerComposition';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ExplainerScene"
      component={ExplainerComposition as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={144}
      fps={24}
      width={540}
      height={960}
      defaultProps={{
        sceneId: 'scene_1',
        title: 'How a Helicopter Flies',
        categoryLabel: 'SCIENTIFIC FACTS',
        rigType: 'helicopter_lift',
        keyLabels: ['MAIN ROTOR LIFT', 'ANTI-TORQUE'],
        cameraAngle: 'wide establishing',
        lensMm: 35,
        narration: 'Spinning rotor blades push air downward to create lift.',
        citations: [{ source: 'NASA Aeronautics', date_or_metric: 'Newton 3rd Law' }],
        words: [],
        aspectRatio: '9:16',
      } satisfies ExplainerProps}
      calculateMetadata={({ props }) => {
        const p = props as unknown as ExplainerProps & { durationSec?: number; width?: number; height?: number };
        const dur = Number(p.durationSec || 6);
        return {
          durationInFrames: Math.max(24, Math.round(dur * 24)),
          fps: 24,
          width: Number(p.width || 540),
          height: Number(p.height || 960),
        };
      }}
    />
  );
};
