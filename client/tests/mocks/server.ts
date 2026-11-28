import { setupServer } from "msw/node"

// Add scenario-specific handlers with server.use(); unhandled HTTP is an error.
export const server = setupServer()
