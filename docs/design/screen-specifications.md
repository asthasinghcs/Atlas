# Screen Specifications

## Purpose

This document defines the purpose, layout, behavior, and future direction of every primary screen in Atlas.

Unlike the UI System, which defines reusable components and interaction rules, this document defines how those components are assembled into complete user experiences.

Every screen should follow the principles established in the Product Identity, Visual Identity, and UI System documents.

---

# 1. Dashboard

## Purpose

The Dashboard provides a high-level overview of the current intelligence landscape.

Its primary objective is to answer one question:

**"What has changed?"**

Users should immediately understand important developments without navigating elsewhere.

## Layout

- Page Header
- Statistics Row
- Featured Insight
- Recent Activity
- Latest Entities
- Recent Reports

## Components Used

- Header
- StatsCard
- InsightCard
- ActivityFeed
- EntityCard
- ReportCard

## Interactions

- Open entity details
- Open reports
- Navigate to related intelligence
- Access supporting evidence

## Empty State

Display a message indicating that no intelligence has been generated yet.

Provide an action to begin ingestion.

## Loading State

Display skeleton loaders while dashboard information is being generated.

## Future Expansion

- Personalized dashboard
- Pinned insights
- Watchlists
- Daily intelligence briefing

---

# 2. Entity Page

## Purpose

The Entity Page acts as the intelligence profile for a single entity.

It should consolidate every known fact, relationship, document, and trend into one location.

## Layout

- Entity Header
- Summary
- Relationship Overview
- Evidence Timeline
- Connected Entities
- Supporting Documents

## Components Used

- EntityCard
- ConfidenceBadge
- TimelineCard
- RelationshipPanel
- DocumentList

## Interactions

- Explore connected entities
- View supporting evidence
- Navigate through relationships
- Open original documents

## Empty State

Indicate that insufficient intelligence exists for this entity.

## Loading State

Display placeholder cards until intelligence is loaded.

## Future Expansion

- Historical evolution
- Influence score
- AI-generated summaries

---

# 3. Knowledge Graph

## Purpose

The Knowledge Graph is the signature experience of Atlas.

It visualizes relationships between entities and allows users to discover hidden connections.

## Layout

- Page Header
- Graph Toolbar
- Interactive Graph
- Node Details Panel

## Components Used

- GraphToolbar
- GraphCanvas
- NodeDetailsPanel
- SearchBar

## Interactions

- Zoom
- Pan
- Select nodes
- Expand relationships
- Filter graph
- Search entities

## Empty State

Display a message when no graph data exists.

## Loading State

Display graph loading animation.

## Future Expansion

- Multiple layouts
- Community detection
- Time-aware graph
- Relationship confidence visualization

---

# 4. Timeline

## Purpose

The Timeline organizes intelligence chronologically.

It helps users understand how entities, trends, and relationships evolve over time.

## Layout

- Page Header
- Timeline Filters
- Chronological Event Feed

## Components Used

- TimelineCard
- FilterBar

## Interactions

- Filter events
- Navigate by date
- Open related entities
- Open evidence

## Empty State

Display a message when no historical intelligence exists.

## Loading State

Display placeholder timeline entries.

## Future Expansion

- Compare time periods
- Animated timeline playback
- Trend progression

---

# 5. Reports

## Purpose

Reports present generated intelligence in an executive-friendly format.

Each report should summarize important developments with supporting evidence.

## Layout

- Page Header
- Report Grid

## Components Used

- ReportCard
- SearchBar
- FilterBar

## Interactions

- Open report
- Search reports
- Filter reports

## Empty State

Display a message when no reports have been generated.

## Loading State

Display placeholder report cards.

## Future Expansion

- Export PDF
- Share reports
- Scheduled reports

---

# 6. Search

## Purpose

Search enables users to rapidly discover entities, documents, reports, and relationships.

Search should become the fastest way to navigate Atlas.

## Layout

- Large Search Bar
- Category Filters
- Results List

## Components Used

- SearchBar
- SearchResult
- FilterBar

## Interactions

- Search
- Filter by category
- Open results
- Navigate to related intelligence

## Empty State

Display a message when no matching results are found.

## Loading State

Display placeholder search results.

## Future Expansion

- Natural language search
- Semantic search
- Query history
- Saved searches

---

# Screen Design Principles

Every screen should answer a clear user question.

Every page should prioritize information over decoration.

Every insight should be supported by evidence.

Navigation should preserve context whenever possible.

Screens should remain consistent with the UI System while allowing each page to emphasize its primary task.

No screen should resemble a generic SaaS dashboard.