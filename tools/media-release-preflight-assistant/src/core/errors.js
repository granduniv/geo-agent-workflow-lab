export class WorkflowError extends Error {
  constructor(message, details = {}) {
    super(message);
    this.name = "WorkflowError";
    this.details = details;
  }
}

export class SafetyError extends Error {
  constructor(message, details = {}) {
    super(message);
    this.name = "SafetyError";
    this.details = details;
  }
}
