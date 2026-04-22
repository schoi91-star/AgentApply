// Types mirrored from backend/app/schemas. Keep loose; backend is the source of truth.

export type Link = { label: string; url: string };

export type Contact = {
  name: string;
  location?: string | null;
  email?: string | null;
  phone?: string | null;
  links: Link[];
};

export type TextBlock = {
  id: string;
  text: string;
  original_text: string;
};

export type Bullet = TextBlock & {
  tags: string[];
  metrics: string[];
};

export type Experience = {
  id: string;
  company: string;
  role: string;
  location?: string | null;
  dates?: string | null;
  context?: string | null;
  bullets: Bullet[];
};

export type Project = {
  id: string;
  name: string;
  tagline?: string | null;
  dates?: string | null;
  links: Link[];
  bullets: Bullet[];
  tech_stack: string[];
};

export type Education = {
  id: string;
  institution: string;
  degree?: string | null;
  dates?: string | null;
  status?: string | null;
  details: TextBlock[];
};

export type Skills = {
  primary: string[];
  infrastructure: string[];
  ai_ml: string[];
  domain: string[];
};

export type Certification = {
  id: string;
  name: string;
  issuer?: string | null;
  date?: string | null;
};

export type ResumeMetadata = {
  schema_version: string;
  created_at?: string | null;
  updated_at?: string | null;
  source_file?: string | null;
  parse_confidence?: number | null;
};

export type Resume = {
  metadata: ResumeMetadata;
  contact: Contact;
  summary?: TextBlock | null;
  education: Education[];
  experience: Experience[];
  projects: Project[];
  skills: Skills;
  certifications: Certification[];
};

export type ResumeRecord = {
  id: string;
  source_file: string | null;
  resume: Resume;
  created_at: string | null;
  updated_at: string | null;
};

export type ResumeSummary = {
  id: string;
  source_file: string | null;
  name: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type JDStructured = {
  company_name: string | null;
  role_title: string | null;
  seniority_level: string | null;
  required_skills: string[];
  preferred_skills: string[];
  responsibilities: string[];
  domain_tags: string[];
  keywords_for_ats: string[];
};

export type JDRecord = {
  id: string;
  raw_text: string;
  structured: JDStructured;
  created_at: string | null;
};

export type JDSummary = {
  id: string;
  role_title: string | null;
  company_name: string | null;
  created_at: string | null;
};

export type DimensionScore = {
  key: string;
  label: string;
  max_points: number;
  raw_score: number;
  weighted_score: number;
  justification: string;
  contributing_bullet_ids: string[];
};

export type MatchRecord = {
  id: string;
  resume_id: string;
  jd_id: string;
  score: number;
  dimensions: DimensionScore[];
  created_at: string | null;
};

export type RewriteStatus = "pending" | "accepted" | "rejected" | "edited";
export type RewriteImpact = "high" | "medium" | "low";

export type RewriteRecord = {
  id: string;
  match_id: string;
  bullet_id: string;
  original_text: string;
  suggested_text: string;
  rationale: string | null;
  impact: RewriteImpact | null;
  status: RewriteStatus;
  final_text: string | null;
  created_at: string | null;
  decided_at: string | null;
};

export const LAST_RESUME_KEY = "agentapply:last_resume_id";
export const LAST_JD_KEY = "agentapply:last_jd_id";
export const LAST_MATCH_KEY = "agentapply:last_match_id";
