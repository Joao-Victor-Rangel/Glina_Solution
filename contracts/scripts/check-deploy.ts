import { checkDeployment } from "./lib/check-deployment.ts";
import { deploymentContext } from "./lib/deployment.ts";

const context = await deploymentContext(process.argv.includes("--confirm-sepolia"), "read");
try {
  await checkDeployment(context);
} finally {
  await context.connection.close();
}
