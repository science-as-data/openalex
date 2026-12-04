#!/usr/bin/env python3
"""Generate the variable tables of the OpenAlex codebook (Tufte handout).

Structure (tables, columns, SQL types, keys) comes from
`../scripts/oa_schema.py`, the pipeline's single source of truth.
Row counts, NULL shares and observed category values come from the loaded
database's catalog (`pg_class.reltuples`, `pg_stats`) -- both are estimates
maintained by ANALYZE, so the script runs in seconds and never scans a table.
Descriptions are hand-written below; the script fails if any column in
`TABLES` lacks one, so the codebook cannot silently drift from the schema.

    python make_codebook.py            # writes tables.tex next to this file
    latexmk -pdf codebook.tex          # builds codebook.pdf

Connection: libpq defaults, overridable with PGHOST/PGUSER/PGDATABASE
(defaults: localhost / simone / openalex; password from ~/.pgpass).
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from oa_schema import ENTITIES, POST_LOAD_INDEXES, TABLES  # noqa: E402

SCHEMA = "openalex"

# ---------------------------------------------------------------------------
# Table-level metadata: one-line purpose and the grain (what one row is).
# ---------------------------------------------------------------------------

TABLE_INFO = {
    "domains": ("Top level of the four-level topic hierarchy.", "one row per domain"),
    "fields": ("Second level of the topic hierarchy (Scopus ASJC-derived fields).", "one row per field"),
    "subfields": ("Third level of the topic hierarchy (ASJC-derived subfields).", "one row per subfield"),
    "topics": ("Leaf level of the topic hierarchy; works are classified into topics by an OpenAlex model.", "one row per topic"),
    "keywords": ("Short phrases assigned to works, derived from topics and text.", "one row per keyword"),
    "concepts": ("Legacy Wikidata-based concept tagging (deprecated in favour of topics but still populated on works).", "one row per concept"),
    "concepts_ids": ("External identifiers of concepts.", "one row per concept"),
    "institutions": ("Organisations that authors are affiliated with (ROR-based).", "one row per institution"),
    "institutions_ids": ("External identifiers of institutions.", "one row per institution"),
    "institutions_geo": ("Location of each institution.", "one row per institution"),
    "institutions_associated_institutions": ("Directed links between related institutions.", "one row per (institution, associated institution)"),
    "institutions_counts_by_year": ("Yearly output and citations of institutions.", "one row per (institution, year)"),
    "institutions_roles": ("The same organisation in its other OpenAlex roles (funder, publisher).", "one row per (institution, role)"),
    "institutions_repositories": ("Repositories (sources) hosted by an institution.", "one row per (institution, repository)"),
    "sources": ("Where works are hosted: journals, repositories, conferences, book series, e-book platforms.", "one row per source"),
    "sources_ids": ("External identifiers of sources.", "one row per source"),
    "sources_counts_by_year": ("Yearly output and citations of sources.", "one row per (source, year)"),
    "publishers": ("Publishing organisations, arranged in a parent/child hierarchy.", "one row per publisher"),
    "publishers_ids": ("External identifiers of publishers.", "one row per publisher"),
    "publishers_counts_by_year": ("Yearly output and citations of publishers.", "one row per (publisher, year)"),
    "publishers_roles": ("The same organisation in its other OpenAlex roles.", "one row per (publisher, role)"),
    "funders": ("Organisations that fund research (Crossref Funder Registry-based).", "one row per funder"),
    "funders_ids": ("External identifiers of funders.", "one row per funder"),
    "funders_counts_by_year": ("Yearly output and citations of funded works.", "one row per (funder, year)"),
    "funders_roles": ("The same organisation in its other OpenAlex roles.", "one row per (funder, role)"),
    "authors": ("Disambiguated author profiles.", "one row per author"),
    "authors_ids": ("External identifiers of authors.", "one row per author"),
    "authors_counts_by_year": ("Yearly output and citations of authors.", "one row per (author, year)"),
    "authors_last_known_institutions": ("Institution(s) of the author's most recent work.", "one row per (author, institution)"),
    "authors_affiliations": ("All institutions an author has been affiliated with, and when.", "one row per (author, institution)"),
    "authors_topics": ("Topics an author publishes in.", "one row per (author, topic)"),
    "awards": ("Individual grants/awards (walden format; replaces the old works.grants array).", "one row per award"),
    "awards_investigators": ("People named on an award.", "one row per (award, investigator)"),
    "works": ("Scholarly documents: articles, books, datasets, theses, preprints, ...", "one row per work"),
    "works_ids": ("External identifiers of works.", "one row per work"),
    "works_locations": ("Every place a work is hosted (publisher site, repository copies, ...).", "one row per (work, location)"),
    "works_open_access": ("Open-access status of the work as a whole.", "one row per work"),
    "works_authorships": ("Author bylines.", "one row per (work, author)"),
    "works_authorship_institutions": ("Institutions attached to each byline.", "one row per (work, author, institution)"),
    "works_authorship_countries": ("Countries attached to each byline.", "one row per (work, author, country)"),
    "works_biblio": ("Volume/issue/page information.", "one row per work"),
    "works_topics": ("Topic classification of works (up to three topics each).", "one row per (work, topic)"),
    "works_keywords": ("Keywords assigned to works.", "one row per (work, keyword)"),
    "works_concepts": ("Legacy concept tags of works.", "one row per (work, concept)"),
    "works_sdgs": ("UN Sustainable Development Goal predictions.", "one row per (work, SDG)"),
    "works_mesh": ("MeSH subject headings (PubMed records only).", "one row per (work, descriptor, qualifier)"),
    "works_awards": ("Links between works and the awards that funded them.", "one row per (work, award)"),
    "works_referenced_works": ("The citation graph: outgoing references.", "one row per (citing work, cited work)"),
    "works_related_works": ("Algorithmically related works.", "one row per (work, related work)"),
    "works_counts_by_year": ("Citations received per year.", "one row per (work, year)"),
}

# Entity singular names, used to fill generic descriptions.
SINGULAR = {
    "domains": "domain", "fields": "field", "subfields": "subfield",
    "topics": "topic", "keywords": "keyword", "concepts": "concept",
    "institutions": "institution", "sources": "source",
    "publishers": "publisher", "funders": "funder", "authors": "author",
    "awards": "award", "works": "work",
}

# ---------------------------------------------------------------------------
# Column descriptions. Lookup order: "table.column", then "*.column" generic.
# {e} = entity singular. Inline LaTeX is allowed (descriptions are not escaped).
# ---------------------------------------------------------------------------

STATS_NOTE = r"from \texttt{summary\_stats}"
D = {
    # --- generic -----------------------------------------------------------
    "*.id": r"OpenAlex ID of the {e}, stored as a full URL. Primary key.",
    "*.display_name": r"Preferred human-readable name of the {e}.",
    "*.description": r"Short free-text description.",
    "*.works_count": r"Number of works associated with the {e}.",
    "*.cited_by_count": r"Total citations received by the works associated with the {e}.",
    "*.oa_works_count": r"Number of those works that are open access.",
    "*.mean_citedness_2yr": r"Two-year mean citedness (" + STATS_NOTE + r"): citations received in the last year by works published in the two preceding years, per work; an impact-factor analogue.",
    "*.h_index": r"$h$-index (" + STATS_NOTE + r"): largest $h$ such that $h$ works have $\ge h$ citations each.",
    "*.i10_index": r"i10-index (" + STATS_NOTE + r"): number of works with $\ge 10$ citations.",
    "*.works_api_url": r"Convenience URL of the API query listing the {e}'s works. Not data.",
    "*.homepage_url": r"Official web site.",
    "*.image_url": r"URL of a logo or image (usually Wikimedia Commons).",
    "*.image_thumbnail_url": r"URL of a thumbnail version of \texttt{image\_url}.",
    "*.alternate_titles": r"JSON array of other names the {e} is known by.",
    "*.country_code": r"ISO 3166-1 alpha-2 country code.",
    "*.updated_date": r"When OpenAlex last changed this record.",
    "*.created_date": r"When the record was first created in OpenAlex.",
    "*.openalex": r"OpenAlex ID again, as it appears in the \texttt{ids} object (duplicates the parent key).",
    "*.wikidata": r"Wikidata URL (\texttt{https://www.wikidata.org/wiki/Q\ldots}).",
    "*.wikipedia": r"English Wikipedia URL.",
    "*.mag": r"Microsoft Academic Graph ID (legacy; present only for records inherited from MAG, pre-2022).",
    "*.ror": r"Research Organization Registry ID, as URL (\texttt{https://ror.org/\ldots}).",
    "*.year": r"Calendar year. The \texttt{counts\_by\_year} arrays cover roughly the last decade only, so this is not a full history.",
    "*.role": r"Role of the organisation in this row.",
    "*.role_id": r"OpenAlex ID of the organisation in that role (an \texttt{I}, \texttt{F} or \texttt{P} ID). Join to the matching entity table.",
    "*.score": r"Model confidence of the assignment, in $[0,1]$.",

    # --- topic hierarchy -----------------------------------------------------
    "domains.id": r"Domain ID, e.g.\ \texttt{https://openalex.org/domains/1}. Primary key.",
    "fields.id": r"Field ID, e.g.\ \texttt{https://openalex.org/fields/17}. The numeric part equals the two-digit ASJC field code. Primary key.",
    "fields.domain_id": r"Parent domain.",
    "subfields.id": r"Subfield ID, e.g.\ \texttt{https://openalex.org/subfields/1702}. The numeric part equals the four-digit ASJC code. Primary key.",
    "subfields.field_id": r"Parent field.",
    "subfields.domain_id": r"Grandparent domain (denormalised).",
    "topics.id": r"Topic ID, e.g.\ \texttt{https://openalex.org/T10017}. Primary key.",
    "topics.description": r"Machine-generated description of the topic.",
    "topics.keywords": r"JSON array of strings: keywords that characterise the topic.",
    "topics.subfield_id": r"Parent subfield.",
    "topics.subfield_display_name": r"Name of the parent subfield (denormalised).",
    "topics.field_id": r"Parent field (denormalised).",
    "topics.field_display_name": r"Name of the parent field (denormalised).",
    "topics.domain_id": r"Parent domain (denormalised).",
    "topics.domain_display_name": r"Name of the parent domain (denormalised).",
    "topics.wikipedia_id": r"Wikipedia URL describing the topic (from \texttt{ids.wikipedia}).",
    "keywords.id": r"Keyword ID: a slug URL, e.g.\ \texttt{https://openalex.org/keywords/td-scdma}. Primary key.",
    "concepts.id": r"Concept ID, e.g.\ \texttt{https://openalex.org/C41008148}. Primary key.",
    "concepts.wikidata": r"Wikidata URL of the concept (concepts are Wikidata entities).",
    "concepts.level": r"Depth in the concept tree: 0 = 19 root disciplines, 5 = most specific.",
    "concepts_ids.concept_id": r"Concept this row describes.",
    "concepts_ids.umls_aui": r"JSON array of UMLS atom unique identifiers (biomedical concepts only).",
    "concepts_ids.umls_cui": r"JSON array of UMLS concept unique identifiers (biomedical concepts only).",

    # --- institutions ------------------------------------------------------
    "institutions.id": r"Institution ID, e.g.\ \texttt{https://openalex.org/I136199984}. Primary key.",
    "institutions.ror": r"ROR ID URL; the canonical external key for institutions.",
    "institutions.type": r"Organisation type, following the ROR vocabulary.",
    "institutions.type_id": r"\texttt{type} as an OpenAlex URL (\texttt{https://openalex.org/institution-types/\ldots}).",
    "institutions.lineage": r"JSON array of institution IDs from the institution itself up through its parents (e.g.\ a lab, its university, the university system).",
    "institutions.is_super_system": r"True for umbrella systems (e.g.\ a state university system) that sit above many institutions.",
    "institutions.display_name_acronyms": r"JSON array of acronyms (e.g.\ \texttt{[\"MIT\"]}).",
    "institutions.display_name_alternatives": r"JSON array of other names, incl.\ other languages.",
    "institutions.status": r"ROR lifecycle status.",
    "institutions_ids.institution_id": r"Institution this row describes.",
    "institutions_ids.grid": r"GRID ID (legacy registry superseded by ROR).",
    "institutions_geo.institution_id": r"Institution this row describes.",
    "institutions_geo.city": r"City name.",
    "institutions_geo.geonames_city_id": r"GeoNames ID of the city.",
    "institutions_geo.region": r"State/province/region, where known.",
    "institutions_geo.country": r"Country name.",
    "institutions_geo.latitude": r"Latitude in decimal degrees (WGS84).",
    "institutions_geo.longitude": r"Longitude in decimal degrees (WGS84).",
    "institutions_associated_institutions.institution_id": r"Institution the relationship starts from.",
    "institutions_associated_institutions.associated_institution_id": r"Related institution.",
    "institutions_associated_institutions.relationship": r"How the associated institution relates to \texttt{institution\_id} (ROR relationship type; \texttt{parent} means the associated one is the parent).",
    "institutions_counts_by_year.institution_id": r"Institution.",
    "institutions_counts_by_year.works_count": r"Works published in \texttt{year}.",
    "institutions_counts_by_year.cited_by_count": r"Citations received in \texttt{year} (by works of any year).",
    "institutions_roles.institution_id": r"Institution.",
    "institutions_roles.works_count": r"Works associated with the organisation in that role.",
    "institutions_repositories.institution_id": r"Hosting institution.",
    "institutions_repositories.repository_id": r"Source ID of the repository (join to \texttt{sources.id}).",
    "institutions_repositories.display_name": r"Repository name.",

    # --- sources -----------------------------------------------------------
    "sources.id": r"Source ID, e.g.\ \texttt{https://openalex.org/S137773608}. Primary key.",
    "sources.issn_l": r"Linking ISSN: the canonical ISSN grouping all media versions of a serial. Best single key for matching to other databases.",
    "sources.issn": r"JSON array of all ISSNs (print, electronic) of the source.",
    "sources.host_organization": r"OpenAlex ID of the hosting organisation: a publisher (\texttt{P\ldots}) for journals, an institution (\texttt{I\ldots}) for repositories.",
    "sources.host_organization_name": r"Name of the host organisation (denormalised).",
    "sources.host_organization_lineage": r"JSON array of the host organisation's ID and its parent publishers.",
    "sources.works_count": r"Number of works hosted by the source.",
    "sources.is_oa": r"True if the source is fully open access (all content free to read).",
    "sources.is_in_doaj": r"True if listed in the Directory of Open Access Journals.",
    "sources.is_in_scielo": r"True if indexed in SciELO.",
    "sources.is_core": r"True if the source is in CWTS's list of \emph{core} sources (international, peer-reviewed, citing and cited in the scholarly literature).",
    "sources.is_ojs": r"True if the journal runs on Open Journal Systems.",
    "sources.is_high_oa_rate": r"True if a high share of the source's works are OA even though the source is not flagged fully OA.",
    "sources.oa_flip_year": r"Year the source flipped to open access, if detected.",
    "sources.type": r"Kind of source.",
    "sources.apc_usd": r"Article processing charge in US dollars, where known.",
    "sources.country_code": r"Country of the source/publisher.",
    "sources.first_publication_year": r"Earliest \texttt{publication\_year} among the source's works.",
    "sources.last_publication_year": r"Latest \texttt{publication\_year} among the source's works.",
    "sources.alternate_titles": r"JSON array of alternative titles (abbreviations, former names, translations).",
    "sources.societies": r"JSON array of \texttt{\{url, organization\}} objects: learned societies associated with the source.",
    "sources.apc_prices": r"JSON array of \texttt{\{price, currency\}} objects: list APCs in their original currencies.",
    "sources_ids.source_id": r"Source this row describes.",
    "sources_ids.issn_l": r"Linking ISSN (duplicates \texttt{sources.issn\_l}).",
    "sources_ids.issn": r"JSON array of ISSNs (duplicates \texttt{sources.issn}).",
    "sources_ids.fatcat": r"Fatcat (Internet Archive) container ID.",
    "sources_counts_by_year.source_id": r"Source.",
    "sources_counts_by_year.works_count": r"Works published in \texttt{year}.",
    "sources_counts_by_year.oa_works_count": r"OA works published in \texttt{year}.",
    "sources_counts_by_year.cited_by_count": r"Citations received in \texttt{year}.",

    # --- publishers --------------------------------------------------------
    "publishers.id": r"Publisher ID, e.g.\ \texttt{https://openalex.org/P4310320990}. Primary key.",
    "publishers.country_codes": r"JSON array of ISO country codes where the publisher operates.",
    "publishers.hierarchy_level": r"Depth in the publisher tree: 0 = top-level parent, 1 = child, 2 = grandchild.",
    "publishers.parent_publisher": r"Immediate parent publisher. \textbf{Caveat:} stored as the Python text of an object, \texttt{\{'id': '\ldots/P\ldots', 'display\_name': '\ldots'\}}, not as a bare ID; extract with \texttt{substring(parent\_publisher from 'https://openalex.org/P[0-9]+')}. NULL for top-level publishers.",
    "publishers.lineage": r"JSON array of publisher IDs from this publisher up to its top-level parent.",
    "publishers.ror_id": r"ROR ID URL of the publisher.",
    "publishers.wikidata_id": r"Wikidata URL of the publisher.",
    "publishers.works_count": r"Works in sources hosted by the publisher (incl.\ child publishers).",
    "publishers.sources_api_url": r"Convenience API URL listing the publisher's sources. Not data.",
    "publishers_ids.publisher_id": r"Publisher this row describes.",
    "publishers_counts_by_year.publisher_id": r"Publisher.",
    "publishers_counts_by_year.works_count": r"Works published in \texttt{year}.",
    "publishers_counts_by_year.cited_by_count": r"Citations received in \texttt{year}.",
    "publishers_roles.publisher_id": r"Publisher.",
    "publishers_roles.works_count": r"Works associated with the organisation in that role.",

    # --- funders -----------------------------------------------------------
    "funders.id": r"Funder ID, e.g.\ \texttt{https://openalex.org/F4320306076}. Primary key.",
    "funders.country_code": r"Country of the funder.",
    "funders.works_count": r"Works that acknowledge the funder.",
    "funders.cited_by_count": r"Citations to works that acknowledge the funder.",
    "funders.awards_count": r"Number of awards (\texttt{awards} rows) attributed to the funder.",
    "funders_ids.funder_id": r"Funder this row describes.",
    "funders_ids.crossref": r"Crossref Funder Registry ID (numeric part of the funder DOI).",
    "funders_ids.doi": r"Funder Registry DOI, e.g.\ \texttt{https://doi.org/10.13039/100000001}.",
    "funders_counts_by_year.funder_id": r"Funder.",
    "funders_counts_by_year.works_count": r"Funded works published in \texttt{year}.",
    "funders_counts_by_year.oa_works_count": r"Funded OA works published in \texttt{year}.",
    "funders_counts_by_year.cited_by_count": r"Citations received in \texttt{year}.",
    "funders_roles.funder_id": r"Funder.",
    "funders_roles.works_count": r"Works associated with the organisation in that role.",

    # --- authors -----------------------------------------------------------
    "authors.id": r"Author ID, e.g.\ \texttt{https://openalex.org/A5023888391}. IDs starting \texttt{A5} are post-2023 re-disambiguated profiles. Primary key.",
    "authors.orcid": r"ORCID URL (\texttt{https://orcid.org/0000-\ldots}), when the profile is linked to one.",
    "authors.display_name": r"Preferred name of the author.",
    "authors.display_name_alternatives": r"JSON array of other name forms observed on bylines.",
    "authors.works_count": r"Works attributed to the author.",
    "authors.cited_by_count": r"Total citations to the author's works.",
    "authors_ids.author_id": r"Author this row describes.",
    "authors_ids.orcid": r"ORCID URL.",
    "authors_ids.scopus": r"Scopus author-profile URL (legacy, sparsely populated).",
    "authors_ids.twitter": r"Twitter/X handle URL (legacy, sparsely populated).",
    "authors_counts_by_year.author_id": r"Author.",
    "authors_counts_by_year.works_count": r"Works published in \texttt{year}.",
    "authors_counts_by_year.oa_works_count": r"OA works published in \texttt{year}.",
    "authors_counts_by_year.cited_by_count": r"Citations received in \texttt{year}.",
    "authors_last_known_institutions.author_id": r"Author.",
    "authors_last_known_institutions.institution_id": r"Institution on the author's most recent work (several if the latest byline lists several).",
    "authors_affiliations.author_id": r"Author.",
    "authors_affiliations.institution_id": r"Institution the author has been affiliated with.",
    "authors_affiliations.years": r"JSON array of integer years in which the author published with that affiliation, e.g.\ \texttt{[2021, 2019, 2018]}.",
    "authors_topics.author_id": r"Author.",
    "authors_topics.topic_id": r"Topic.",
    "authors_topics.count": r"Number of the author's works classified in the topic.",
    "authors_topics.score": r"Topic weight for the author (the \texttt{value}/\texttt{score} reported by OpenAlex; share-like).",

    # --- awards ------------------------------------------------------------
    "awards.id": r"Award ID, e.g.\ \texttt{https://openalex.org/G1346583}. Primary key.",
    "awards.display_name": r"Title of the funded project.",
    "awards.description": r"Abstract or project narrative.",
    "awards.funder_award_id": r"Grant number as assigned by the funder (e.g.\ an NIH project number). Not unique across funders.",
    "awards.amount": r"Awarded amount, in \texttt{currency}.",
    "awards.currency": r"ISO 4217 currency of \texttt{amount}.",
    "awards.funder_id": r"Funder that made the award.",
    "awards.funder_display_name": r"Name of the funder (denormalised).",
    "awards.funder_ror_id": r"ROR ID URL of the funder (denormalised).",
    "awards.funder_doi": r"Funder Registry DOI of the funder, without \texttt{https://doi.org/} prefix.",
    "awards.funding_type": r"Kind of award (36 values; most frequent shown).",
    "awards.funder_scheme": r"Funder's own programme or mechanism code (e.g.\ NIH activity code \texttt{R01}, \texttt{F31}).",
    "awards.provenance": r"Data source the award record was harvested from (36 values; most frequent shown).",
    "awards.start_date": r"Award start date.",
    "awards.end_date": r"Award end date.",
    "awards.start_year": r"Year of \texttt{start\_date}.",
    "awards.end_year": r"Year of \texttt{end\_date}.",
    "awards.landing_page_url": r"Page describing the award at the funder or registry.",
    "awards.doi": r"DOI of the award itself (Crossref grant DOIs), where one exists.",
    "awards.funded_outputs_count": r"Number of works linked to the award.",
    "awards_investigators.award_id": r"Award.",
    "awards_investigators.role": r"\texttt{lead} = principal investigator, \texttt{co\_lead} = co-PI, \texttt{investigator} = other named person.",
    "awards_investigators.given_name": r"Given name(s), as reported by the funder (often upper case).",
    "awards_investigators.family_name": r"Family name, as reported by the funder.",
    "awards_investigators.orcid": r"ORCID of the investigator, if reported. Not linked to \texttt{authors}.",
    "awards_investigators.affiliation_name": r"Affiliation as free text (not linked to \texttt{institutions}).",
    "awards_investigators.affiliation_country": r"Affiliation country as free text.",

    # --- works -------------------------------------------------------------
    "works.id": r"Work ID, e.g.\ \texttt{https://openalex.org/W2741809807}. Primary key.",
    "works.doi": r"DOI as a URL (\texttt{https://doi.org/10.\ldots}), lower-cased. Indexed.",
    "works.title": r"Title of the work.",
    "works.display_name": r"Same as \texttt{title} (kept for API symmetry).",
    "works.publication_year": r"Year of publication (earliest known). Indexed.",
    "works.publication_date": r"Full date of publication (earliest known); day/month default to 01 when unknown.",
    "works.language": r"ISO 639-1 language code detected from title and abstract.",
    "works.type": r"Work type (Crossref-derived vocabulary).",
    "works.countries_distinct_count": r"Number of distinct countries among the authors' affiliations.",
    "works.institutions_distinct_count": r"Number of distinct institutions among the authors' affiliations.",
    "works.authors_count": r"Number of authorships on the byline.",
    "works.locations_count": r"Number of locations (rows in \texttt{works\_locations}).",
    "works.referenced_works_count": r"Number of references resolved to OpenAlex works (rows in \texttt{works\_referenced\_works}).",
    "works.fwci": r"Field-Weighted Citation Impact: citations divided by the expected citations of works with the same subfield, type and publication year (1 = world average).",
    "works.has_fulltext": r"True if OpenAlex has full text (used for search).",
    "works.has_content": r"JSON object of booleans saying which full-text renditions OpenAlex holds, e.g.\ \texttt{\{\"pdf\": false, \"grobid\_xml\": false\}}.",
    "works.is_retracted": r"True if the work has been retracted (Retraction Watch).",
    "works.is_paratext": r"True for front matter, tables of contents, covers and similar non-scholarly content.",
    "works.is_xpac": r"True for works in the expanded-coverage ``xpac'' set added with the walden release (mostly repository and DataCite records); excluded by default in the API.",
    "works.cited_by_count": r"Number of citing works in OpenAlex.",
    "works.cited_by_percentile_year_min": r"Lower bound of the work's citation percentile among works of the same publication year (ties make it an interval).",
    "works.cited_by_percentile_year_max": r"Upper bound of that percentile.",
    "works.citation_normalized_percentile": r"Citation percentile normalised by subfield, type and year, in $[0,1]$.",
    "works.is_in_top_1_percent": r"True if \texttt{citation\_normalized\_percentile} $\ge 0.99$.",
    "works.is_in_top_10_percent": r"True if \texttt{citation\_normalized\_percentile} $\ge 0.90$.",
    "works.primary_topic_id": r"Highest-scoring topic (equals the \texttt{works\_topics} row with \texttt{is\_primary}). Indexed.",
    "works.primary_location_source_id": r"Source of the primary location, i.e.\ the journal/venue of record. Indexed.",
    "works.indexed_in": r"JSON array of the bibliographic databases the work appears in (\texttt{arxiv}, \texttt{crossref}, \texttt{datacite}, \texttt{doaj}, \texttt{pubmed}).",
    "works.apc_list": r"JSON object \texttt{\{value, currency, value\_usd\}}: the venue's list APC at publication.",
    "works.apc_paid": r"JSON object \texttt{\{value, currency, value\_usd\}}: APC actually paid (list price, or OpenAPC data when available).",
    "works.abstract_inverted_index": r"JSON object mapping each word of the abstract to the list of its 0-based positions, e.g.\ \texttt{\{\"We\": [0], \"show\": [1]\}}. Rebuild the abstract by sorting words by position.",
    "works_ids.work_id": r"Work this row describes.",
    "works_ids.doi": r"DOI URL (duplicates \texttt{works.doi}).",
    "works_ids.pmid": r"PubMed ID as URL (\texttt{https://pubmed.ncbi.nlm.nih.gov/\ldots}). Indexed.",
    "works_ids.pmcid": r"PubMed Central ID as URL.",
    "works_locations.work_id": r"Work.",
    "works_locations.location_position": r"0-based position of the location in the work's \texttt{locations} array.",
    "works_locations.is_primary": r"True for the location of record (\texttt{primary\_location}); normally one per work.",
    "works_locations.is_best_oa": r"True for the best open-access copy (\texttt{best\_oa\_location}).",
    "works_locations.source_id": r"Source hosting this copy (NULL for unresolved web locations).",
    "works_locations.landing_page_url": r"URL of the landing page.",
    "works_locations.pdf_url": r"Direct URL of a PDF, where known.",
    "works_locations.is_oa": r"True if this copy is free to read.",
    "works_locations.version": r"Manuscript version of this copy (NULL if unknown).",
    "works_locations.license": r"Licence of this copy (NULL if none detected).",
    "works_locations.license_id": r"\texttt{license} as an OpenAlex URL.",
    "works_locations.is_published": r"True if \texttt{version} is \texttt{publishedVersion}.",
    "works_locations.is_accepted": r"True if \texttt{version} is accepted or published.",
    "works_locations.raw_source_name": r"Venue name as it appears in the upstream record, before matching to a source.",
    "works_locations.provenance": r"Upstream feed that contributed the location.",
    "works_open_access.work_id": r"Work.",
    "works_open_access.is_oa": r"True if any copy of the work is free to read.",
    "works_open_access.oa_status": r"Unpaywall-style OA category: \texttt{gold} (in an OA journal), \texttt{diamond} (OA journal, no APC), \texttt{hybrid} (OA with licence in a subscription journal), \texttt{bronze} (free, no licence), \texttt{green} (repository copy only), \texttt{closed}.",
    "works_open_access.oa_url": r"URL of the best OA copy.",
    "works_open_access.any_repository_has_fulltext": r"True if a repository holds a full-text copy.",
    "works_authorships.work_id": r"Work.",
    "works_authorships.author_position": r"Byline position class. Byline order is not otherwise preserved.",
    "works_authorships.author_id": r"Disambiguated author.",
    "works_authorships.author_display_name": r"Author's preferred name (denormalised from \texttt{authors}).",
    "works_authorships.raw_author_name": r"Name exactly as printed on the byline.",
    "works_authorships.is_corresponding": r"True if flagged as corresponding author (coverage is partial).",
    "works_authorship_institutions.work_id": r"Work.",
    "works_authorship_institutions.author_id": r"Author on that work.",
    "works_authorship_institutions.institution_id": r"Institution the author listed on that work.",
    "works_authorship_countries.work_id": r"Work.",
    "works_authorship_countries.author_id": r"Author on that work.",
    "works_authorship_countries.country_code": r"ISO country code of the author's affiliation on that work (also inferred from raw affiliation strings without a matched institution).",
    "works_biblio.work_id": r"Work.",
    "works_biblio.volume": r"Volume (text: may be non-numeric).",
    "works_biblio.issue": r"Issue (text).",
    "works_biblio.first_page": r"First page (text: e.g.\ \texttt{e1234}).",
    "works_biblio.last_page": r"Last page (text).",
    "works_topics.work_id": r"Work.",
    "works_topics.topic_id": r"Topic assigned to the work.",
    "works_topics.is_primary": r"True for the primary (highest-scoring) topic; equals \texttt{works.primary\_topic\_id}.",
    "works_keywords.work_id": r"Work.",
    "works_keywords.keyword_id": r"Keyword assigned to the work.",
    "works_keywords.score": r"Relevance score of the keyword, in $[0,1]$.",
    "works_concepts.work_id": r"Work.",
    "works_concepts.concept_id": r"Concept tagged on the work.",
    "works_concepts.score": r"Concept classifier score, in $[0,1]$.",
    "works_sdgs.work_id": r"Work.",
    "works_sdgs.sdg_id": r"UN SDG URL, \texttt{https://metadata.un.org/sdg/1} \ldots\ \texttt{/17}.",
    "works_sdgs.display_name": r"SDG name (17 values).",
    "works_sdgs.score": r"Classifier score; OpenAlex reports SDGs with score $> 0.4$.",
    "works_mesh.work_id": r"Work.",
    "works_mesh.descriptor_ui": r"MeSH descriptor unique ID (e.g.\ \texttt{D006801}).",
    "works_mesh.descriptor_name": r"MeSH descriptor name (e.g.\ \texttt{Humans}).",
    "works_mesh.qualifier_ui": r"MeSH qualifier (subheading) ID; NULL when the descriptor is unqualified.",
    "works_mesh.qualifier_name": r"MeSH qualifier name (e.g.\ \texttt{metabolism}).",
    "works_mesh.is_major_topic": r"True if the heading is a major topic of the article.",
    "works_awards.work_id": r"Work.",
    "works_awards.award_id": r"Award acknowledged by the work. Join to \texttt{awards} for funder and grant number.",
    "works_referenced_works.work_id": r"Citing work.",
    "works_referenced_works.referenced_work_id": r"Cited work. Reverse the join (index on this column) to get citing works.",
    "works_related_works.work_id": r"Work.",
    "works_related_works.related_work_id": r"A related work, chosen by OpenAlex from shared concepts and recency. Not a citation link.",
    "works_counts_by_year.work_id": r"Work.",
    "works_counts_by_year.cited_by_count": r"Citations received in \texttt{year}.",
}

# Category columns whose observed values (pg_stats.most_common_vals) are shown.
SHOW_VALUES = {
    "institutions.type", "institutions.status",
    "institutions_associated_institutions.relationship",
    "institutions_roles.role", "publishers_roles.role", "funders_roles.role",
    "sources.type", "publishers.hierarchy_level", "concepts.level",
    "awards.currency", "awards.funding_type", "awards.provenance",
    "awards_investigators.role",
    "works.type", "works.language",
    "works_locations.version", "works_locations.license",
    "works_locations.provenance", "works_open_access.oa_status",
    "works_authorships.author_position", "topics.domain_display_name",
}
MAX_VALUES = 20

# Join targets for *_id columns, for the "links to" annotation.
LINK = {
    "domain_id": "domains", "field_id": "fields", "subfield_id": "subfields",
    "topic_id": "topics", "primary_topic_id": "topics",
    "keyword_id": "keywords", "concept_id": "concepts",
    "institution_id": "institutions",
    "associated_institution_id": "institutions",
    "source_id": "sources", "primary_location_source_id": "sources",
    "repository_id": "sources", "publisher_id": "publishers",
    "funder_id": "funders", "author_id": "authors", "award_id": "awards",
    "work_id": "works", "referenced_work_id": "works",
    "related_work_id": "works",
}

# ---------------------------------------------------------------------------


def psql(sql):
    env = dict(os.environ)
    env.setdefault("PGHOST", "localhost")
    env.setdefault("PGUSER", "simone")
    env.setdefault("PGDATABASE", "openalex")
    out = subprocess.run(["psql", "-X", "-At", "-F", "\x1f", "-c", sql],
                         env=env, check=True, capture_output=True, text=True)
    return [line.split("\x1f") for line in out.stdout.splitlines() if line]


def tex(s):
    """Escape plain text for LaTeX."""
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
           "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
           "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(rep.get(c, c) for c in s)


def ttname(s):
    """Identifier in typewriter with break opportunities after underscores."""
    return r"\texttt{" + tex(s).replace(r"\_", r"\_\allowbreak{}") + "}"


def parse_pg_array(s):
    """Parse a one-dimensional PostgreSQL text array literal."""
    s = s.strip()[1:-1]
    out, cur, q, i = [], "", False, 0
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\":
                i += 1
                cur += s[i]
            elif c == '"':
                q = False
            else:
                cur += c
        elif c == '"':
            q = True
        elif c == ",":
            out.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    out.append(cur)
    return out


def human(n):
    n = float(n)
    for unit, div in (("bn", 1e9), ("m", 1e6), ("k", 1e3)):
        if n >= div:
            v = n / div
            return f"{v:.1f}\\,{unit}" if v < 100 else f"{v:.0f}\\,{unit}"
    return f"{int(n)}"


def nbytes(b):
    for unit, div in (("TB", 2**40), ("GB", 2**30), ("MB", 2**20), ("kB", 2**10)):
        if b >= div:
            v = b / div
            return f"{v:.1f}\\,{unit}" if v < 100 else f"{v:.0f}\\,{unit}"
    return f"{b}\\,B"


def describe(table, col, entity):
    key = f"{table}.{col}"
    txt = D.get(key) or D.get(f"*.{col}")
    if txt is None:
        return None
    return txt.replace("{e}", SINGULAR[entity])


def main():
    rows = psql(
        "select c.relname, greatest(c.reltuples,0)::bigint, "
        "pg_total_relation_size(c.oid) from pg_class c "
        f"join pg_namespace n on n.oid=c.relnamespace where n.nspname='{SCHEMA}' "
        "and c.relkind='r'")
    size = {r[0]: (int(r[1]), int(r[2])) for r in rows}
    stats = {}
    for t, a, nf, nd, mcv in psql(
            "select tablename, attname, null_frac, n_distinct, "
            "coalesce(most_common_vals::text,'') from pg_stats "
            f"where schemaname='{SCHEMA}'"):
        stats[(t, a)] = (float(nf), float(nd), parse_pg_array(mcv) if mcv else [])

    missing = [f"{t}.{c}" for e in ENTITIES for t, cols in TABLES[e].items()
               for c, _ in cols if describe(t, c, e) is None]
    if missing:
        sys.exit("no description for: " + ", ".join(missing))
    absent = [t for e in ENTITIES for t in TABLES[e] if t not in size]
    if absent:
        print("warning: not in database: " + ", ".join(absent), file=sys.stderr)

    out = []
    w = out.append

    # ---- overview table ----------------------------------------------------
    w(r"\begin{fullwidth}")
    w(r"\footnotesize")
    w(r"\begin{longtable}{@{}l r r l@{}}")
    w(r"\toprule Table & Rows & Size & One row per \\ \midrule \endhead")
    w(r"\bottomrule \endfoot")
    total_rows = total_size = 0
    for e in ENTITIES:
        for t in TABLES[e]:
            n, b = size.get(t, (0, 0))
            total_rows += n
            total_size += b
            grain = TABLE_INFO[t][1].replace("one row per ", "")
            name = r"\hyperref[tab:%s]{%s}" % (t, ttname(t))
            if t == e:
                name = r"\textbf{" + name + "}"
            w(f"{name} & {human(n)} & {nbytes(b)} & {tex(grain)} \\\\")
        w(r"\addlinespace[2pt]")
    w(r"\midrule")
    w(f"\\textit{{Total}} & {human(total_rows)} & {nbytes(total_size)} & \\\\")
    w(r"\end{longtable}")
    w(r"\end{fullwidth}")
    (HERE / "overview.tex").write_text("\n".join(out) + "\n")

    # ---- per-entity sections -----------------------------------------------
    out = []
    w = out.append
    for e in ENTITIES:
        w(r"\section{%s}\label{ent:%s}" % (e.capitalize(), e))
        for t, cols in TABLES[e].items():
            n, b = size.get(t, (0, 0))
            purpose, grain = TABLE_INFO[t]
            keys = POST_LOAD_INDEXES.get(e, {}).get(t, [])
            pk = [c for kind, c in keys if kind == "pk"]
            idx = [c for kind, c in keys if kind == "idx"]
            w(r"\needspace{9\baselineskip}")
            w(r"\subsection{%s}\label{tab:%s}" % (ttname(t), t))
            note = [f"$\\approx${human(n)} rows", nbytes(b)]
            if pk:
                note.append("PK: " + ", ".join(ttname(", ".join(p)) for p in pk))
            if idx:
                note.append("Indexed: " + ", ".join(ttname(", ".join(i)) for i in idx))
            w(tex(purpose) + r" \emph{Grain: " + tex(grain) + ".}")
            w(r"\tablemeta{" + r" \enskip\textperiodcentered\enskip ".join(note) + "}")
            w("")
            w(r"\begin{vartable}")
            for c, typ in cols:
                nf, nd, mcv = stats.get((t, c), (None, None, []))
                desc = describe(t, c, e)
                tgt = LINK.get(c)
                if tgt:
                    desc += r" $\rightarrow$\,\hyperref[tab:%s]{\texttt{%s}}" % (
                        tgt, tex(tgt))
                if f"{t}.{c}" in SHOW_VALUES and mcv:
                    vals = mcv[:MAX_VALUES]
                    more = r", \ldots" if nd > len(vals) or nd < 0 else ""
                    desc += r"\newline{\color{valgray}\textit{Values:} " + \
                        ", ".join(r"\texttt{%s}" % tex(v) for v in vals) + more + "}"
                null = "--" if nf is None else (
                    "0" if nf == 0 else (f"{100 * nf:.0f}" if 0.01 <= nf <= 0.99 else
                     ("$<$1" if nf < 0.01 else ("$>$99" if nf < 1 else "100"))))
                w(f"{ttname(c)} & \\texttt{{{tex(typ)}}} & {null} & {desc} \\\\")
            w(r"\end{vartable}")
            w("")
    (HERE / "tables.tex").write_text("\n".join(out) + "\n")
    print(f"wrote overview.tex, tables.tex "
          f"({sum(len(c) for e in ENTITIES for c in TABLES[e].values())} variables)")


if __name__ == "__main__":
    main()
