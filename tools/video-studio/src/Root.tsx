import React from "react";
import { Composition } from "remotion";
import { MybBrandIntro } from "./MybBrandIntro";
import { ChaCa2DCharacter } from "./ChaCa2DCharacter";
import { ComicSketchPromo } from "./ComicSketchPromo";
import { ChibiRigged15s } from "./ChibiRigged15s";
import { ChibiMultiPose } from "./ChibiMultiPose";
import { ArgMultiPhotoPromo } from "./ArgMultiPhotoPromo";
import { ArgSportLookbook } from "./ArgSportLookbook";
import {
  DynamicMotionPromo,
  DynamicMotionProps,
  defaultDynamicMotionProps,
} from "./DynamicMotionPromo";
import { ShotcraftCleanDemo } from "./ShotcraftCleanDemo";
import { MybisLaunchFilm } from "./MybisLaunchFilm";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="MybBrandIntro"
        component={MybBrandIntro}
        durationInFrames={120}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="DynamicMotionPromo"
        component={DynamicMotionPromo}
        durationInFrames={600}
        fps={60}
        width={1080}
        height={1920}
        defaultProps={defaultDynamicMotionProps}
        calculateMetadata={({ props }: { props: DynamicMotionProps }) => {
          const count = props.scenes?.length || 3;
          return {
            durationInFrames: 120 + count * 130 + 90,
          };
        }}
      />
      <Composition
        id="ChaCa2DCharacter"
        component={ChaCa2DCharacter}
        durationInFrames={600}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ShotcraftCleanDemo"
        component={ShotcraftCleanDemo}
        durationInFrames={540}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="MybisLaunchFilm"
        component={MybisLaunchFilm}
        durationInFrames={660}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ComicSketchPromo"
        component={ComicSketchPromo}
        durationInFrames={540}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ChibiRigged15s"
        component={ChibiRigged15s}
        durationInFrames={900}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ChibiMultiPose"
        component={ChibiMultiPose}
        durationInFrames={900}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ArgMultiPhotoPromo"
        component={ArgMultiPhotoPromo}
        durationInFrames={900}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="ArgSportLookbook"
        component={ArgSportLookbook}
        durationInFrames={720}
        fps={60}
        width={1080}
        height={1920}
      />
    </>
  );
};
