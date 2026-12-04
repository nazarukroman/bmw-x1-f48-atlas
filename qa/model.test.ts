import assert from 'node:assert/strict';
import test from 'node:test';

import { parts } from '../src/catalog.ts';
import { diagnose } from '../src/diagnostics.ts';
import { faults } from '../src/faults.ts';
import { differentialGearRatio, finalDriveRatio, initialFrame, scenarios, stepSimulation } from '../src/simulation.ts';
import { sources } from '../src/sources.ts';

function near(actual: number, expected: number) {
  assert.ok(Math.abs(actual - expected) < 1e-8, `Expected ${actual} to be near ${expected}`);
}

function run(id: string, controls: Partial<(typeof scenarios)[number]['inputs']> = {}, faultId?: string) {
  const scenario = scenarios.find((item) => item.id === id);
  assert.ok(scenario);
  const inputs = { ...scenario.inputs, ...controls };
  let frame = initialFrame();
  for (let tick = 0; tick < 600; tick++) {
    frame = stepSimulation(frame, inputs, 1 / 60, id, faultId);
  }
  return frame;
}

test('rotations remain connected in every preset and when the driver overrides the clutch', () => {
  for (const preset of scenarios) {
    for (const manual of [null, 0, 0.6, 1]) {
      const state = run(preset.id, { manual });
      near(state.carrierAngle, (state.leftAngle + state.rightAngle) / 2);
      near(state.pinionAngle, state.carrierAngle * finalDriveRatio);
      near(state.spiderAngle, (state.rightAngle - state.carrierAngle) * differentialGearRatio);
      near(state.inputAngle, ((state.frontLeftAngle + state.frontRightAngle) * finalDriveRatio) / 2);
    }
  }
});

test('an open coupling rolls from both ends; engine braking reverses load while the car keeps rolling forward', () => {
  const stopped = run('standstill');
  near(stopped.inputAngle, 0);
  near(stopped.pinionAngle, 0);
  assert.ok(stopped.engineAngle > 0);
  const cruise = run('cruise');
  near(cruise.rearLoad, 0);
  assert.ok(cruise.pinionAngle > 0 && cruise.inputAngle > 0);
  const braking = run('engine-braking');
  assert.ok(braking.rearLoad < 0 && braking.frontLoad < 0);
  assert.ok(braking.leftAngle > 0 && braking.pinionAngle > 0);
});

test('cornering changes left and right speeds; pressure suppresses clutch slip and faults limit torque', () => {
  const leftTurn = run('corner', { steering: 230 });
  const rightTurn = run('corner', { steering: -230 });
  near(leftTurn.leftAngle, rightTurn.rightAngle);
  assert.ok(leftTurn.rightAngle > leftTurn.leftAngle);
  const open = run('front-slip', { manual: 0 });
  const locked = run('front-slip', { manual: 1 });
  assert.ok(open.inputAngle - open.pinionAngle > locked.inputAngle - locked.pinionAngle);
  const pumpFault = run('front-slip', { manual: 1 }, 'pump-failure');
  const circuitFault = run('front-slip', { manual: 1 }, 'low-pressure');
  const worn = run('front-slip', { manual: 1 }, 'clutch-wear');
  const disabled = run('front-slip', { manual: 1 }, 'control-failure');
  assert.ok(pumpFault.pressure < locked.pressure && circuitFault.pressure < locked.pressure);
  assert.ok(worn.rearLoad < locked.rearLoad);
  near(worn.pressure, locked.pressure);
  near(disabled.pumpAngle, 0);
  near(disabled.rearLoad, 0);
});

test('the piston takes up clearance before the clutch can transmit any rear torque', () => {
  const preset = scenarios.find((item) => item.id === 'acceleration');
  assert.ok(preset);
  const inputs = { ...preset.inputs, manual: 1 };
  const moving = stepSimulation(initialFrame(), inputs, 0.001, preset.id);
  assert.ok(moving.stroke > 0 && moving.stroke < 1);
  near(moving.closure, 0);
  near(moving.rearLoad, 0);
  const clamped = stepSimulation(moving, inputs, 0.05, preset.id);
  near(clamped.stroke, 1);
  assert.ok(clamped.closure > 0 && clamped.rearLoad > 0);
});

test('the symptom guide can leave causes unranked, explain opposing evidence and suggest checks outside the rear axle', () => {
  assert.deepEqual(diagnose({}), []);
  assert.deepEqual(diagnose({ temperature: 'hot' }), []);
  assert.equal(diagnose({ sound: 'whistle', rpm: 'yes', speed: 'no' })[0].part, 'engine');
  assert.equal(diagnose({ errors: 'yes' })[0].part, 'ecu');
  const road = diagnose({ sound: 'hum', speed: 'yes', turn: 'side', lift: 'yes' });
  const wheel = road.find((item) => item.part === 'wheels');
  assert.ok(wheel && wheel.for.length && wheel.against.length && wheel.check.length);
});

test('all catalog, fault and source references resolve; current and historical numbers are searchable records', () => {
  const ids = new Set(parts.map((part) => part.id));
  const sourceIds = new Set(sources.map((source) => source.id));
  assert.equal(ids.size, parts.length);
  assert.equal(sourceIds.size, sources.length);
  for (const part of parts) {
    for (const id of part.related) assert.ok(ids.has(id), id);
    assert.ok(part.sources.length);
    for (const id of part.sources) assert.ok(sourceIds.has(id), id);
  }
  for (const fault of faults) {
    assert.ok(fault.parts.length && fault.sources.length);
    for (const id of fault.parts) assert.ok(ids.has(id), id);
    for (const id of fault.sources) assert.ok(sourceIds.has(id), id);
  }
  const numbers = new Set(parts.flatMap((part) => [part.number, ...(part.supplies ?? []).map((item) => item.number)]));
  for (const number of [
    '33108871238',
    '33108871237',
    '33108663457',
    '33149470037',
    '33108696084',
    '33108841536',
    '83222413512',
    '83222413513',
    '33108841514',
    '33108841535',
  ]) {
    assert.ok(numbers.has(number), number);
  }
});

test('rendered gears have matching contact directions and the inside wheels turn slower on both locks', async () => {
  const { MeshStandardMaterial, Quaternion, Vector3 } = await import('three');
  const { buildAssembly } = await import('../src/geometry/assembly.ts');
  const { buildVehicle } = await import('../src/geometry/vehicle.ts');
  const material = new MeshStandardMaterial();
  const palette = {
    cast: material,
    edge: material,
    silver: material,
    gear: material,
    shaft: material,
    dark: material,
    black: material,
    rubber: material,
    recess: material,
    copper: material,
    brass: material,
    steel: material,
    red: material,
    fluid: material,
    oil: material,
    blue: material,
  };
  const identity = new Quaternion();
  const assembly = buildAssembly(palette);
  const vehicle = buildVehicle(palette);
  const preset = scenarios.find((scenario) => scenario.id === 'corner');
  assert.ok(preset);
  const zero = initialFrame();
  for (const steering of [-200, 200]) {
    const frame = stepSimulation(zero, { ...preset.inputs, steering }, 0.001, preset.id);
    for (const update of vehicle.updates) update(frame, 0, null, 'cutaway');
    vehicle.root.updateMatrixWorld(true);
    const wheels = vehicle.parts.filter((part) => part.id === 'wheels');
    for (const front of [false, true]) {
      const axle = wheels.filter((part) => part.group.position.x < 0 === front);
      const inner = axle.find((part) => part.group.position.z * steering > 0)!.group;
      const outer = axle.find((part) => part.group.position.z * steering < 0)!.group;
      const innerSteering = inner.children[0];
      if (front) {
        const heading = innerSteering
          .localToWorld(new Vector3(-1, 0, 0))
          .sub(innerSteering.getWorldPosition(new Vector3()));
        assert.ok(heading.z * steering > 0, 'front wheel points towards the inside of the turn');
      }
      const innerTravel = innerSteering.children[0].quaternion.angleTo(identity);
      const outerTravel = outer.children[0].children[0].quaternion.angleTo(identity);
      assert.ok(innerTravel > 0 && outerTravel > innerTravel, 'inside tire rotates more slowly');
    }
  }
  const pinion = assembly.parts.find((part) => part.id === 'pinion')!.group.children[0];
  const crown = assembly.parts.find((part) => part.id === 'ring-gear')!.group.children[0];
  const contact = new Vector3(0.28, 0, -0.42);
  const pinionMarker = pinion.worldToLocal(contact.clone());
  const crownMarker = crown.worldToLocal(contact.clone());
  const frame = stepSimulation(zero, { ...preset.inputs, steering: 0 }, 0.001, preset.id);
  for (const update of assembly.updates) update(frame, 0, null, 'cutaway');
  const pinionTravel = pinion.localToWorld(pinionMarker).sub(contact);
  const crownTravel = crown.localToWorld(crownMarker).sub(contact);
  assert.ok(pinionTravel.length() > 0 && crownTravel.length() > 0);
  assert.ok(
    pinionTravel.normalize().dot(crownTravel.normalize()) > 0.999,
    'gear flanks sweep past the contact in the same direction',
  );
});
