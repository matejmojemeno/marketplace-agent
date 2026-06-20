# AI Marketplace Agent

An AI-powered retrieval system for searching second-hand marketplaces using natural language search, semantic retrieval, and eventually multimodal search.

---

# Motivation

Second-hand marketplaces contain a huge amount of valuable information, but finding relevant listings is often difficult.

Traditional marketplace search relies heavily on keyword matching. This creates several problems:

- Sellers use inconsistent terminology.
- Product descriptions are often incomplete.
- Similar products may be listed under different names.
- Marketplace search engines are often simplistic.
- Users must manually search multiple websites.
- Users often do not know the exact keywords that sellers use.

The goal of this project is to build an intelligent retrieval system capable of understanding user intent and finding relevant listings across multiple marketplaces.

The goal is **not** to build another chatbot.

The goal is to build a retrieval-first system that combines:

- Information Retrieval (IR)
- Natural Language Processing (NLP)
- Query Planning
- Ranking Systems
- Recommendation Techniques

Image-based retrieval is considered a future extension rather than a core dependency of the first version.

---

# Project Goals

The system should be able to:

- Search multiple second-hand marketplaces.
- Understand natural language queries.
- Expand queries automatically.
- Extract constraints from user requests.
- Perform semantic matching.
- Track saved searches.
- Track favorite listings.
- Learn from user feedback.
- Estimate market prices for products.

Future goals:

- Reverse image search.
- Visual similarity search.
- Multimodal ranking.

---

# Example Queries

### Natural Language Search

> I want a gray couch for a small apartment under €300.

> Looking for an iPhone with at least 128 GB storage under €300.

> Find a lightweight gravel bike suitable for long-distance riding.

### Future Reverse Image Search

The user uploads an image.

The system:

1. Generates a textual description.
2. Creates retrieval queries.
3. Searches marketplaces.
4. Retrieves candidate listings.
5. Optionally compares candidate images.
6. Returns the most relevant results.

---

# Core Idea

Instead of performing a single marketplace search, the system acts as a retrieval planner.

Example:

User query:

```text
gray couch
```

Planner output:

```json
{
  "retrieval_queries": [
    "couch",
    "sofa",
    "sectional sofa",
    "corner sofa"
  ],

  "semantic_attributes": [
    "gray",
    "modern",
    "minimalist"
  ]
}
```

The retrieval layer executes multiple searches and combines the results.

This approach improves recall while preserving relevance.

---

# Design Principle

Retrieval quality is the most important component of the system.

All downstream components depend on retrieving good candidate listings:

- Semantic ranking
- Price estimation
- Recommendations
- Future image-based retrieval
- Future personalization

If relevant candidates are not retrieved, no ranking model can recover them later.

For this reason, the project prioritizes retrieval quality over model complexity.

---

# High-Level Architecture

```text
User Query
     │
     ▼
Query Planner
     │
     ▼
Retrieval Layer
     │
     ▼
Marketplace Search
     │
     ▼
Candidate Listings
     │
     ▼
Ranking
     │
     ▼
Final Results
```

---

# Query Planner

The planner is responsible for understanding user intent and generating retrieval strategies.

Responsibilities:

- Query decomposition
- Query expansion
- Synonym generation
- Constraint extraction
- Category detection

Input:

```text
gray iphone at least 128gb under 300€
```

Output:

```json
{
  "category": "phone",

  "retrieval_queries": [
    "iphone 128gb",
    "iphone 256gb",
    "iphone pro 128gb"
  ],

  "constraints": {
    "price_max": 300,
    "storage_min": 128
  },

  "semantic_attributes": [
    "gray iphone"
  ]
}
```

The planner should use a small local LLM whenever possible.

Candidate models:

- Qwen
- Gemma
- Mistral

---

# Retrieval Strategy

The project intentionally avoids building a complete mirror of marketplace websites.

Instead, retrieval is performed on demand.

```text
User Query
     │
     ▼
Planner
     │
     ▼
Marketplace Search
     │
     ▼
Candidate Listings
     │
     ▼
Ranking
```

The system only processes listings returned by marketplace searches.

Benefits:

- Lower storage requirements
- Lower bandwidth usage
- Lower legal risk
- More respectful towards marketplace operators

---

# Candidate Collection

For each retrieved listing, the system may collect:

- URL
- Title
- Price
- Location
- Description
- Listing metadata

The exact amount of stored data should be minimized.

The system is not intended to become a permanent archive of marketplace data.

---

# Semantic Retrieval

The first production-ready version of the project focuses entirely on text-based retrieval.

Candidate listings are embedded after retrieval.

Potential embedding models:

- multilingual-e5
- BGE-M3

Used for:

- Semantic matching
- Synonym handling
- Query understanding
- Cross-language retrieval

Embeddings are generated only for retrieved candidates.

The system does not maintain a complete embedding index of marketplace listings.

---

# Ranking

The final ranking combines multiple signals.

Example:

```python
score = (
    0.7 * normalized_text_similarity +
    0.2 * normalized_constraint_score +
    0.1 * normalized_metadata_score
)
```

Possible ranking signals:

- Text similarity
- Price relevance
- Category confidence
- Constraint satisfaction
- Location relevance

All signals must be normalized before combination.

Future versions may use:

- Learning-to-Rank
- LambdaMART
- XGBoost Ranker

---

# Price Estimation

The system should eventually estimate market prices.

Example:

```text
iPhone 13 128GB
```

The system:

1. Finds comparable listings.
2. Extracts prices.
3. Removes outliers.
4. Estimates a fair market value.

Potential approaches:

- Median pricing
- Similarity-weighted pricing
- Regression models

---

# Authentication

Initial version:

- Single-user deployment
- No authentication required

Future versions:

- JWT authentication
- Multi-user support
- OAuth providers

Authentication becomes necessary once favorites, saved searches, and notifications are shared across multiple users.

---

# Favorites

Users can save listings.

Stored information:

- URL
- Title
- Price
- Timestamp
- Metadata

The system can periodically verify:

- Listing availability
- Price changes
- Listing removal

---

# Saved Searches

Users can save search queries.

Example:

```text
gray couch under 300€
```

The system can periodically:

- Refresh results
- Detect new listings
- Detect price drops
- Notify users

---

# Relevance Feedback

Users can mark results as:

- Relevant
- Not Relevant

Example:

```json
{
  "query": "gray couch",
  "listing": "listing_url",
  "relevant": true
}
```

Future uses:

- Personalized ranking
- Learning-to-rank
- Recommendation systems

---

# Future: Image-Based Retrieval

Image processing is intentionally postponed until a stable text-based retrieval system exists.

The primary goal is to first build a useful product without relying on image analysis.

Potential future capabilities:

- Reverse image search
- Visual similarity search
- Color matching
- Style matching

Potential models:

- CLIP
- SigLIP

Potential architecture:

```text
Input Image
     │
     ▼
Vision-Language Model
     │
     ▼
Generated Description
     │
     ▼
Query Planner
     │
     ▼
Marketplace Search
     │
     ▼
Candidate Listings
     │
     ▼
Image Similarity Evaluation
     │
     ▼
Final Ranking
```

A key design assumption is that marketplace crawling will require delays and rate limiting.

Those waiting periods may later be used for:

- Downloading candidate images
- Generating image embeddings
- Running image comparisons

This allows image processing work to overlap with unavoidable retrieval latency.

The exact image pipeline remains an open design decision and is intentionally deferred until the retrieval system proves useful.

---

# Data Storage

Preferred storage:

- URLs
- Metadata
- Query history
- User feedback
- Favorites
- Saved searches

Potentially stored:

- Planner outputs
- Cached search results

The project should avoid:

- Full marketplace mirrors
- Large image archives
- Permanent storage of unnecessary marketplace data

---

# Supported Marketplaces

Initial target:

- Bazoš

Potential future sources:

- Sbazar
- Hyperinzerce
- Aukro

Facebook Marketplace is intentionally out of scope for the first version.

---

# Known Risks

## Marketplace Anti-Scraping Measures

Marketplace websites may introduce:

- Rate limits
- CAPTCHAs
- Bot detection
- IP blocking

Playwright and browser automation can help, but scraping reliability is the largest technical risk of the project.

The system should:

- Respect rate limits
- Avoid aggressive crawling
- Minimize requests
- Prefer retrieval-first strategies

---

## Retrieval Quality

The overall quality of the system depends heavily on candidate generation.

If relevant listings are not retrieved, no ranking model can recover them later.

For this reason, retrieval quality is considered the most important engineering problem in the project.

---

## Search Latency

The project intentionally favors respectful retrieval over aggressive crawling.

As a result:

- Searches may take several seconds.
- Multiple retrieval queries may be executed.
- Ranking may occur while additional requests are still in progress.

Low latency is considered less important than retrieval quality and responsible marketplace access.

---

# Technology Stack

## Backend

- FastAPI

## Frontend

Planned stack:

- Next.js
- TypeScript
- Tailwind CSS

The frontend should provide:

- Search interface
- Favorites
- Saved searches
- Search history
- Price estimation tools

---

## Database

- PostgreSQL

---

## Crawling

- Playwright
- aiohttp
- BeautifulSoup

---

## Queue System

- Redis
- Celery

---

## Embeddings

Text:

- multilingual-e5
- BGE-M3

---

## Local LLMs

- Qwen
- Gemma
- Mistral

---

## Model Serving

- Ollama
- vLLM

---

## Monitoring

- Prometheus
- Grafana

---

## Deployment

Development:

- Docker Compose

Future:

- Kubernetes

---

# Proposed Repository Structure

```text
backend/
│
├── api/
├── planner/
├── retrieval/
├── crawlers/
├── ranking/
├── embeddings/
├── db/
├── schemas/
├── workers/
└── config/

frontend/

tests/

scripts/

docker/
```

---

# Development Roadmap

## Phase 1

MVP

- Bazoš integration
- Single category
- Basic retrieval
- Simple UI

Goal:

```text
query
↓
Bazoš
↓
results
```

---

## Phase 2

Query Planner

- Query expansion
- Constraint extraction
- Intent detection

Goal:

```text
query
↓
multiple searches
↓
merged results
```

---

## Phase 3

Semantic Ranking

- Text embeddings
- Similarity ranking

Goal:

```text
query
↓
candidate listings
↓
semantic reranking
```

---

## Phase 4

Favorites and Saved Searches

- Saved listings
- Availability tracking
- Price tracking

---

## Phase 5

Price Estimation

- Comparable listing detection
- Outlier removal
- Market value estimation

---

## Phase 6

Image-Based Retrieval

- Image understanding
- Visual similarity
- Reverse image search

Goal:

```text
image
↓
description
↓
retrieval
↓
visual comparison
```

---

## Phase 7

Personalization

- Relevance feedback
- Learning-to-rank
- Recommendation systems

---

# Long-Term Vision

Build a retrieval-first AI marketplace assistant capable of:

- Understanding user intent
- Searching multiple marketplaces
- Performing semantic retrieval
- Estimating market prices
- Learning from user behavior
- Supporting multimodal search in the future

The focus of the project is retrieval quality, ranking quality, and search engineering rather than chatbot-style interactions.
