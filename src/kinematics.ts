export const finalDriveRatio = 34 / 20;
export const differentialGearRatio = 16 / 12;

export interface ShaftAngles {
  inputAngle: number;
  pinionAngle: number;
  carrierAngle: number;
  leftAngle: number;
  rightAngle: number;
  frontLeftAngle: number;
  frontRightAngle: number;
  spiderAngle: number;
  pumpAngle: number;
  engineAngle: number;
}

export interface DriveState {
  speed: number;
  steering: number;
  throttle: number;
  slipDemand: number;
  coupling: number;
  pumpSpeed: number;
}

export function advanceKinematics(previous: ShaftAngles, drive: DriveState, seconds: number): ShaftAngles {
  const { speed, steering, throttle, slipDemand, coupling, pumpSpeed } = drive;
  const rollingRate = speed * 0.075;
  const roadSteer = ((steering / 15) * Math.PI) / 180;
  const trackSplit = 0.29 * Math.tan(roadSteer);
  const frontFreeRate = rollingRate / Math.cos(roadSteer) + slipDemand * (1.4 + rollingRate);
  const frontRate = rollingRate + (frontFreeRate - rollingRate) * (1 - coupling);
  const leftTravel = rollingRate * (1 - trackSplit) * seconds;
  const rightTravel = rollingRate * (1 + trackSplit) * seconds;
  return {
    inputAngle: previous.inputAngle + frontRate * finalDriveRatio * seconds,
    pinionAngle: previous.pinionAngle + rollingRate * finalDriveRatio * seconds,
    carrierAngle: previous.carrierAngle + rollingRate * seconds,
    leftAngle: previous.leftAngle + leftTravel,
    rightAngle: previous.rightAngle + rightTravel,
    frontLeftAngle: previous.frontLeftAngle + frontRate * (1 - trackSplit) * seconds,
    frontRightAngle: previous.frontRightAngle + frontRate * (1 + trackSplit) * seconds,
    spiderAngle: previous.spiderAngle + ((rightTravel - leftTravel) * differentialGearRatio) / 2,
    pumpAngle: previous.pumpAngle + pumpSpeed * seconds,
    engineAngle: previous.engineAngle + (1.5 + throttle * 3.1 + frontRate) * seconds,
  };
}
