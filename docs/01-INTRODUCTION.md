# 1. Introduction

## 1.1 Background

Online shopping has become a normal part of everyday life, but the infrastructure behind it is out of reach for many small and independent sellers. Building and maintaining a storefront, handling payments, and attracting customers all require time and money that a small seller often does not have. Existing marketplace platforms solve part of this problem, but they tend to charge high commissions or offer limited control over how products are presented.

## 1.2 Purpose of the Project

ShopSphere is a multi-vendor e-commerce platform that provides one shared marketplace in which many independent sellers can list and manage their own products, while customers browse, buy, and track orders from several sellers in a single checkout. The idea is similar to the seller model used by large marketplaces such as Etsy or Flipkart, scoped down to a feature set that can be designed, built, tested, and documented within a single semester.

## 1.3 Overview of the System

The system is a web application with three types of registered users: **customers**, **sellers**, and **administrators**. Visitors who are not logged in (guests) can browse and search the catalogue before registering (section 8.1).

- **Customers** browse and search the catalogue, add products from different sellers to one cart, pay once, and track each item of their order.
- **Sellers** register a store, list and maintain their own products, and update the fulfilment status of the items they have sold.
- **Administrators** approve new sellers, oversee all orders on the platform, and view management reports.
- **An AI-assisted feature** suggests a product category to the seller from the title and description of a new listing, saving time and keeping the catalogue consistently organised.

## 1.4 Intended Audience

This document is intended for the project guide and evaluators who assess the work, for future developers who may maintain or extend the system, and for any reader who wants to understand how the system was designed and why.

## 1.5 Organisation of This Document

| Section | Title | What it covers |
|---|---|---|
| 1 | Introduction | Background, purpose, and overview |
| 2 | Project Definition | Problem statement, objectives, scope, and deliverables |
| 3 | Project Profile | Key facts about the project at a glance |
| 4 | Tools and Technology | Technology stack with justification, tools, and deployment environment |
| 5 | Feasibility Study | Technical, economic, operational, schedule, and legal feasibility |
| 6 | Modules of the System | The functional modules, their API endpoints, and the machine learning module |
| 7 | Features of the System | What the system offers each user, including security features |
| 8 | Users of the System | User roles and their permissions |
| 9 | Architecture Diagram | System architecture and the key design decisions |
| 10 | UML Diagrams | Class, use case, sequence, and activity diagrams |
| 11 | Database Design | Entity-relationship diagram and data dictionary |
| 12 | GUI Design | Mock screens of the main user interfaces |
| 13 | MIS Reports Design | Design of the management reports |
| 14 | Conclusion and Future Scope | Summary, testing, limitations, and future scope |
