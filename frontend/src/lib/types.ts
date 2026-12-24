export type EventRole = 'EVENT_HEAD' | 'EVENT_DEPUTY_HEAD' | 'EVENT_VOLUNTEER'
export type DepartmentRole = 'CORE' | 'DEPUTY_CORE' | 'SUPER_COORDINATOR' | 'COORDINATOR' | 'VOLUNTEER'
export type Assignment = { id: number; event_id: number; event_name: string; event_role: string; permissions: string[] }
export type User = { id: number; name: string; email: string; department_role: DepartmentRole | null; is_active: boolean; assignments: Assignment[] }
export type CompetitionMode = 'INTER_HOUSE' | 'OPEN'
export const HOUSE_NAMES = ['Sundarbans', 'Saranda', 'Nilgiri', 'Nallamala', 'Pichavaram', 'Bandipur', 'Wayanad', 'Namdapha', 'Gir', 'Kaziranga', 'Corbett', 'Kanha'] as const
export type HouseName = typeof HOUSE_NAMES[number]
export type Event = { id: number; slug: string; name: string; category: string; sport_type: string; competition_mode: CompetitionMode; tagline: string; description: string; banner_url: string; accent: string; published: boolean; status: string; page_config: {modules?: string[]; [key:string]: unknown}; scoring_config: Record<string, unknown>; sections: Section[]; page_content: PageContent[] }
export type Section = { id: number; title: string; section_type: string; content: string; sort_order: number; visible: boolean }
export type PageContentKind = 'CATEGORIES' | 'ROUTE' | 'GALLERY' | 'VENUES' | 'PARTICIPANTS'
export type PageContent = { id:number; event_id:number; kind:PageContentKind; title:string; description:string; url:string; metadata:Record<string,unknown>; sort_order:number; visible:boolean; updated_at?:string }
export type Match = { id: number; event_id: number; title: string; round_name: string; group_name: string; category_name: string; participant_a: string; participant_b: string; participant_a_house: string; participant_b_house: string; venue: string; scheduled_at: string | null; status: string; score: Record<string, unknown>; result_summary: string; winner: string; result_state: string; updated_at?: string }
export type PublicFixture = Match & { event_name: string; event_slug: string; sport_type: string; category: string; competition_mode: CompetitionMode }
export type Announcement = { id: number; event_id: number | null; title: string; body: string; priority: 'NORMAL' | 'IMPORTANT' | 'URGENT'; published: boolean; created_at: string; updated_at?: string; event_name?: string; event_slug?: string; scope?: 'EVENT' | 'GENERAL' }
export type PublicContact = { id:number; event_id:number|null; name:string; title:string; email:string; phone:string; sort_order:number; is_active:boolean; updated_at?:string }
export type Overview = { event_count:number; upcoming_matches:number; pending_results:number; published_announcements:number; events:Event[]; recent_activity:{id:number;action:string;entity_type:string;entity_id:number|null;event_id:number|null;created_at:string}[] }

export type Performance = { id:number; event_id:number; category_name:string; participant_name:string; house_name:string; performance_label:string; performance_value:number; performance_unit:string; direction:string; note:string; result_state:string; rank?:number; updated_at?:string }
