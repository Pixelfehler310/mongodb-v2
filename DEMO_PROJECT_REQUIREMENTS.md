# Demo Project Requirements

## Purpose

This document defines the requirements for a small, presentation-friendly MongoDB demo project. The project is intended to show typical MongoDB usage through a simple web interface.

The project is not meant to be a full product, not a benchmark system, and not a general-purpose data platform. Its primary purpose is to explain MongoDB concepts clearly in a live setting.

Simplicity is a core requirement. The project should stay intentionally small, easy to understand, and easy to present.

## Core Goal

The demo project shall show how MongoDB works in a realistic but simple example by allowing a user to:

1. view stored documents,
2. filter and select data through a user interface,
3. inspect the full document structure,
4. see the corresponding MongoDB query,
5. see a matching code example,
6. view at least one simple aggregation result.

The application should make it easy to explain the relationship between:

- data shown in the UI,
- document structure in MongoDB,
- query logic,
- application code.

## Guiding Principles

1. Simplicity has higher priority than completeness.
2. The project should demonstrate a few MongoDB concepts very clearly instead of many concepts superficially.
3. Every visible feature should have a clear teaching purpose.
4. Architecture should be minimal and easy to explain.
5. The application should be reliable in a live demo.
6. The project should be useful as a small example architecture for similar MongoDB-based applications.

## Example Domain

The recommended demo domain is Sensor Events.

This domain fits well because it naturally supports:

- embedded documents,
- arrays,
- filters on nested fields,
- time-based queries,
- simple aggregations.

### Example Document

```json
{
  "_id": "evt_1001",
  "sensorId": "sensor-berlin-01",
  "timestamp": "2026-05-16T10:15:00Z",
  "type": "temperature",
  "value": 21.7,
  "unit": "C",
  "tags": ["indoor", "lab", "critical"],
  "location": {
    "site": "Berlin",
    "building": "A",
    "room": "Lab-2"
  },
  "device": {
    "vendor": "Bosch",
    "model": "T-200"
  }
}
```

This structure should help demonstrate typical MongoDB strengths:

- document-oriented storage,
- nested object structures,
- arrays inside documents,
- flexible schema,
- aggregation over event-like data.

## Scope

The project shall be a small web application connected to MongoDB.

It should provide a clear demonstration of:

- document storage,
- document browsing,
- filtering,
- selection,
- aggregation,
- visible query logic,
- visible application code.

The project shall not attempt to cover broader concerns such as authentication, benchmarking, multi-user collaboration, or production-hardening.

## Main User Scenario

A presenter opens the application and demonstrates the following flow:

1. show a list of sensor events,
2. filter the list by one or more fields,
3. open one event and inspect the full document,
4. explain the corresponding MongoDB query,
5. show the code example for the same action,
6. run a simple aggregation and show the result visually.

The project is successful if this flow works smoothly and is easy to understand for an audience.

## Functional Requirements

### FR1. Web Interface

The system shall provide a simple web interface.

The interface shall include at least these areas:

1. a filter area,
2. a results list,
3. a document detail view,
4. a query and code panel.

The interface should be understandable without prior explanation.

### FR2. Document List View

The system shall display a list of documents from MongoDB.

The list view shall:

1. show a limited initial result set, for example 25 or 50 documents,
2. sort entries by timestamp descending,
3. allow selecting a document,
4. display the most relevant summary fields.

The list should show at least:

- event ID,
- sensor ID,
- type,
- value,
- timestamp,
- one location field.

### FR3. Document Detail View

The system shall display the full document of a selected result.

The detail view shall:

1. show the raw document in a human-readable structure,
2. make nested fields clearly visible,
3. make arrays clearly visible,
4. stay close to the JSON representation stored in MongoDB.

This view should make the document-oriented nature of MongoDB easy to explain.

### FR4. Filtering

The system shall support a small set of simple, typical MongoDB filters.

Mandatory filters:

1. filter by `sensorId`,
2. filter by `type`,
3. filter by time range,
4. filter by a value in the `tags` array,
5. filter by a nested field such as `location.site`.

Optional but useful filters:

1. numeric range filter on `value`,
2. combined filter conditions,
3. simple text search over selected fields.

The filter UI shall remain simple. It shall not become a generic query builder.

### FR5. Combined Filters

The system shall allow combining several simple filters at the same time.

The application shall update the results when filters change.

The application shall also update the visible query accordingly.

### FR6. Query Display

The system shall display the MongoDB query corresponding to the current view.

The query display shall:

1. update automatically when filters change,
2. be formatted for readability,
3. match the currently visible result selection,
4. use realistic MongoDB syntax.

The query display may show examples such as:

- `find({...})`,
- `sort({...})`,
- `limit(...)`,
- `aggregate([...])`.

This requirement is one of the most important requirements of the demo project.

### FR7. Code Display

The system shall display a short application-code example matching the current action.

Examples may include:

- `collection.find({...})`,
- `collection.find_one({...})`,
- `collection.aggregate([...])`.

The code display shall:

1. be short and didactic,
2. match the selected UI action,
3. avoid unnecessary production complexity,
4. use one consistent language style throughout the project.

A Python example using `pymongo` or a JavaScript example using the MongoDB driver is acceptable. Only one style should be used in the project to keep it simple.

### FR8. Aggregation Demonstration

The system shall include at least one simple aggregation demo.

Suitable examples are:

1. average value per sensor type,
2. number of events per site,
3. number of events per day,
4. average value per sensor.

The aggregation feature shall:

1. be selectable from the UI,
2. show the result as a simple chart or table,
3. show the corresponding aggregation pipeline.

The goal is to demonstrate that MongoDB is useful not only for storage but also for data analysis workflows.

### FR9. Seed Data

The system shall work with prepared demo data.

The demo data shall:

1. be loadable without manual data entry,
2. be deterministic or stable enough for reliable presentations,
3. include enough records for meaningful filtering and aggregation,
4. remain small enough for fast local execution.

Recommended size:

- 20 to 50 sensors,
- 200 to 1000 events,
- 3 to 5 event types,
- 3 to 5 sites,
- 5 to 10 tags.

### FR10. Live Data Relationship

The system shall make clear that the UI is showing real MongoDB data.

At minimum:

1. changing filters changes the visible results,
2. changing filters changes the visible query,
3. the selected document shows the actual stored structure.

Optional enhancement:

- a button to insert a sample document live and show the new result immediately.

This enhancement is useful, but not required for the first version if it would increase complexity too much.

### FR11. Reset Action

The system shall provide a simple way to reset all active filters.

### FR12. Stable Local Startup

The system shall support a simple local startup flow.

A developer or presenter should be able to:

1. start MongoDB,
2. seed demo data,
3. start the application,
4. open the UI,
5. immediately begin the demo.

## Non-Functional Requirements

### NFR1. Simplicity

Simplicity is the highest-priority non-functional requirement.

If a feature increases conceptual or technical complexity without strong demo value, it should be excluded.

### NFR2. Understandability

The system shall be understandable to an audience with limited prior knowledge of MongoDB.

### NFR3. Presentability

The system shall be reliable enough for live demonstration in a seminar, presentation, or technical walkthrough.

### NFR4. Responsiveness

Standard interactions such as loading, filtering, selecting, and opening details should feel immediate in a local environment.

### NFR5. Low Setup Effort

The project shall be runnable locally with a small number of setup steps.

### NFR6. Small Scope

The project shall intentionally remain small.

Version 1 should focus only on the core educational flow.

### NFR7. Readability

The UI, query panel, and code panel shall be visually clear and not overloaded with information.

### NFR8. Architectural Clarity

The architecture shall be easy to explain in a few minutes.

### NFR9. Reusability

The project should be useful as a simple example architecture for later MongoDB-based projects.

### NFR10. Low Operational Complexity

The project should not depend on a large number of services or complex infrastructure.

## Out of Scope

The following items are explicitly not part of the demo project:

1. PostgreSQL comparison,
2. benchmark execution,
3. performance metrics such as p95 or p99,
4. historical benchmark dashboards,
5. authentication and user management,
6. authorization and role models,
7. multi-tenant support,
8. production-grade security concepts,
9. generic no-code query building,
10. microservice decomposition,
11. complex write workflows,
12. enterprise deployment concerns.

These topics belong in other systems, especially the separate benchmark and metrics project.

## Recommended Minimal Architecture

The architecture should remain intentionally small.

Recommended logical components:

1. frontend,
2. small backend or API layer,
3. MongoDB,
4. seed script.

The system should avoid unnecessary supporting systems such as:

- message queues,
- caches,
- background workers,
- large orchestration setups,
- multiple databases.

The architecture should primarily exist to make the data flow explainable:

- UI action,
- backend request,
- MongoDB query,
- result shown in the UI.

## Recommended UI Structure

A single main page is sufficient for version 1.

The main page should contain:

1. filter bar,
2. results list,
3. document detail panel,
4. query and code panel.

An optional second view for aggregation results is acceptable if it stays lightweight.

The project should avoid adding many screens.

## Data Requirements

The demo data should include:

1. different sensor IDs,
2. different event types,
3. different timestamps,
4. multiple tags,
5. nested location data,
6. embedded device data,
7. enough variation for meaningful aggregation.

The data should be realistic enough to feel useful, but not so large that the project becomes slow or hard to manage.

## Acceptance Criteria

The first version of the project shall be considered successful if the following demo sequence works:

1. start the application,
2. load or seed the demo data,
3. view all events in the UI,
4. filter by `sensorId` or `type`,
5. filter by `location.site`,
6. filter by a tag value,
7. open one document and inspect the full structure,
8. show the matching `find` query,
9. show the matching code example,
10. execute one aggregation,
11. show the aggregation result visually,
12. show the matching aggregation pipeline.

If these twelve steps are possible in a clear and stable way, the project fulfills its main purpose.

## Version 1 Scope Recommendation

To keep complexity low, version 1 should include only:

1. demo seed data,
2. list view,
3. four or five simple filters,
4. detail view,
5. visible MongoDB query,
6. visible code example,
7. one aggregation view.

Everything else should be treated as optional.

## Summary Requirement Statement

The demo project shall be a small, locally runnable web application that demonstrates a typical MongoDB document-oriented workflow through a simple UI. It shall allow users to browse, filter, inspect, and aggregate MongoDB data while simultaneously showing the matching query and a small code example. The highest priorities are simplicity, teaching clarity, and presentation readiness.
