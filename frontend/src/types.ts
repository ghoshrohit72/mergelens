export type Status='verified'|'stale'|'missing'|'failed'|'pending'|'invalid';
export type Rule={job:string;label:string;required:boolean;max_age_hours:number};
export type Evidence={job:string;commit:string;status:'success'|'failed'|'pending'|'skipped';collected_at:string;pipeline_id:number;job_id:number;url?:string|null;run_attempt?:number|null};
export type Bundle={project:string;ref:string;target_commit:string;source:'synthetic'|'gitlab'|'github'|'manual';workflow?:string|null;rules:Rule[];evidence:Evidence[]};
export type Check=Rule&{status:Status;reason:string;evidence:Evidence|null};
export type Passport={schema_version:number;evaluated_at:string;input:Bundle;verdict:'ready'|'blocked';counts:Record<Status,number>;blockers:number;checks:Check[];integrity_sha256:string};
export type History={id:string;evaluated_at:string;project:string;target_commit:string;verdict:'ready'|'blocked';source:Bundle['source'];blockers:number};
