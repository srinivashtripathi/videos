import { RigFn } from './mechanismCore';
import { gearTrainRig, beltDriveRig, rackPinionRig, escapementRig, ratchetRig, camFollowerRig } from './mechanismRigsA';
import { engineRig, hydraulicRig, pulleyRig, leverRig, fourbarRig, screwRig } from './mechanismRigsB';
import { pinTumblerRig, zipperRig, springLatchRig, siphonRig, turbineRig } from './mechanismRigsC';
import {
  electricMotorRig,
  transformerRig,
  transistorSwitchRig,
  solenoidValveRig,
  speakerCoilRig,
  differentialGearRig,
  planetaryGearRig,
  refrigerationLoopRig,
  cameraShutterRig,
} from './mechanismRigsD';

export const MECHANISM_RIGS: Record<string, RigFn> = {
  gear_train: gearTrainRig,
  belt_drive: beltDriveRig,
  rack_pinion: rackPinionRig,
  escapement: escapementRig,
  ratchet: ratchetRig,
  cam_follower: camFollowerRig,
  four_stroke: engineRig,
  crank_slider: engineRig,
  hydraulic: hydraulicRig,
  pulley: pulleyRig,
  lever: leverRig,
  fourbar: fourbarRig,
  screw: screwRig,
  pin_tumbler: pinTumblerRig,
  zipper: zipperRig,
  spring_latch: springLatchRig,
  siphon: siphonRig,
  turbine: turbineRig,
  electric_motor: electricMotorRig,
  transformer: transformerRig,
  transistor_switch: transistorSwitchRig,
  solenoid_valve: solenoidValveRig,
  speaker_coil: speakerCoilRig,
  differential_gear: differentialGearRig,
  planetary_gear: planetaryGearRig,
  refrigeration_loop: refrigerationLoopRig,
  camera_shutter: cameraShutterRig,
};

export function resolveRig(name: string): RigFn {
  return MECHANISM_RIGS[name] || gearTrainRig;
}
