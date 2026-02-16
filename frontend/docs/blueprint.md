# **App Name**: Mapping Maestro

## Core Features:

- Data Ingestion: Parse and ingest data from boq_v2.json, boq_v3.json, and final_mapping_report.json into the PostgreSQL database.
- Mapping Review (V3-centric): Display items from V3 with suggestions from V2, allowing users to review and edit mappings.
- Mapping Review (V2-centric): Display items from V2 with their current best match in V3, allowing users to review and edit mappings.
- Mapping Edit: Enable users to edit and correct mappings, reorder suggestions, add/remove suggestions, and mark the best match using searchable dropdowns.
- Audit Log: Maintain an audit log of all changes made to the mappings, including who made the change, when, and what was changed.
- Data Export: Allow users to export the reviewed and corrected mappings in CSV/Excel formats.
- Search and Filter: Implement efficient search, filtering, and pagination across all data views.

## Style Guidelines:

- Primary color: A saturated blue (#4285F4) to represent trust and stability, reflecting the app's reliability.
- Background color: A light blue (#E3F2FD) to create a clean, modern, and non-intrusive backdrop for the data.
- Accent color: A vibrant green (#34A853) for highlighting key actions and successful operations.
- Body and headline font: 'Inter', a grotesque-style sans-serif with a modern, neutral look suitable for both headlines and body text.
- Use clear, professional icons from a library like Material Design Icons to represent different actions and statuses.
- Implement a clean and intuitive layout, with clear separation between data views and editing options.
- Use subtle animations and transitions to provide feedback on user interactions and improve the overall user experience.