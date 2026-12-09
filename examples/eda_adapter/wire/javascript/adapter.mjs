// Synthetic UEIF adapter wire example. No EDA tool is executed.
import readline from "node:readline";

const protocol = "ueif.adapter.v1";
const adapterId = "example.javascript";
const operations = ["inspect_example"];
const jobs = new Map();
let nextJob = 1;

const capabilities = {
  schema_version: "1.0",
  adapter_id: adapterId,
  adapter_version: "1.0.0",
  tool_name: "Synthetic JavaScript Example",
  tool_version: "0",
  operations,
  input_formats: ["application/json"],
  output_formats: ["application/json"],
  limits: {},
  metadata: { example: true, execution: "synthetic" }
};

function write(message) {
  process.stdout.write(JSON.stringify(message) + "\n");
}

function respond(id, result) {
  write({ protocol, kind: "response", id, result });
}

function fail(id, code, message) {
  write({ protocol, kind: "error", id, error: { code, message } });
}

function handle(message) {
  if (!message || message.protocol !== protocol || message.kind !== "request") {
    throw new Error("invalid_request_envelope");
  }
  if (typeof message.id !== "string" || !message.id.trim()) {
    throw new Error("invalid_correlation_id");
  }
  const params = message.params ?? {};
  switch (message.method) {
    case "initialize":
      respond(message.id, {
        protocol,
        adapter_id: adapterId,
        adapter_version: "1.0.0",
        minimum_ueif_api: "1.0.0",
        maximum_ueif_api: "1.0.0",
        capabilities
      });
      return;
    case "submit": {
      const request = params.request;
      if (!request || typeof request !== "object" || !operations.includes(request.operation)) {
        fail(message.id, "unsupported_operation", "request operation is not supported");
        return;
      }
      const jobId = "javascript-example-job-" + nextJob++;
      jobs.set(jobId, "queued");
      respond(message.id, { provider_job_id: jobId });
      return;
    }
    case "status": {
      const jobId = params.provider_job_id;
      if (typeof jobId !== "string" || !jobId.trim()) {
        fail(message.id, "invalid_job_id", "provider_job_id is required");
        return;
      }
      respond(message.id, { state: jobs.get(jobId) ?? "unknown" });
      return;
    }
    case "cancel": {
      const jobId = params.provider_job_id;
      if (typeof jobId !== "string" || !jobId.trim()) {
        fail(message.id, "invalid_job_id", "provider_job_id is required");
        return;
      }
      const accepted = jobs.get(jobId) === "queued";
      if (accepted) jobs.set(jobId, "cancelled");
      respond(message.id, { accepted });
      return;
    }
    case "shutdown":
      respond(message.id, { accepted: true });
      input.close();
      return;
    default:
      fail(message.id, "unsupported_method", "adapter wire method is not supported");
  }
}

const input = readline.createInterface({
  input: process.stdin,
  crlfDelay: Infinity
});

input.on("line", (line) => {
  if (Buffer.byteLength(line, "utf8") > 1024 * 1024) {
    fail("unknown", "message_too_large", "wire message exceeds 1 MiB");
    input.close();
    return;
  }
  let message;
  try {
    message = JSON.parse(line);
    handle(message);
  } catch (_error) {
    const id = message && typeof message.id === "string" ? message.id : "unknown";
    fail(id, "invalid_message", "message could not be processed");
  }
});
