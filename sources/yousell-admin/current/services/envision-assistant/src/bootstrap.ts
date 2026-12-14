// Process entry. Applies host bindings BEFORE any yousell module is evaluated
// (provider.ts reads the paid-AI opt-in flag and keys at module load).
import { applyHostEnvironment, installEgressGuard } from './host-bindings';

const envReport = applyHostEnvironment();
const egress = installEgressGuard();
console.log(
  `[envision-assistant] host bindings: kept=${envReport.keptSecretNames.join(',')} dropped=${envReport.droppedSecretNames} ` +
    `paidOptIn=${envReport.paidProprietaryOptIn} egress=${egress.allowedHosts.length} hosts`,
);
// @ts-expect-error -- sibling bundle produced by build.mjs
const app = await import('./app.mjs');
await app.start(app.createMediaDeps());
