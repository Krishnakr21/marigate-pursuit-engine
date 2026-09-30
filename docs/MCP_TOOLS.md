# Integrations

The app does not use MCP. These are the internal services agents and endpoints call.

| Class | Module | Used by | Connected to a real service |
|---|---|---|---|
| `ChatCompletionsProvider` | `app.integrations.llm` | Research, outreach, transcript analysis | Yes, with an API key |
| `MockEmailProvider` | `app.integrations.email` | Approval gate | No, simulated |
| `MockLinkedInProvider` | `app.integrations.linkedin` | Approval gate | No, simulated |
| `MockCalendarProvider` | `app.integrations.calendar` | Approval gate, cadences | No, simulated |
| `ExcelImporter`, `ExcelExporter` | `app.excel` | Excel endpoints | Not applicable |
| `KnowledgeService` | `app.knowledge.rag_engine` | Research, outreach, knowledge endpoints | Not applicable |

The simulated providers return `"simulated": true` with every result.
