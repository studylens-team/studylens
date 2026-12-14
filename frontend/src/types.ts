export interface Module {
  id: number;
  user_id: string;
  title: string;
  description: string;
  professor_instructions: string;
  important_topics: string;
  excluded_topics: string;
  mastery_score: number;
  created_at: string;
}

export interface ModuleCreateInput {
  title: string;
  description?: string;
  professor_instructions?: string;
  important_topics?: string;
  excluded_topics?: string;
}

export interface Document {
  id: number;
  module_id: number;
  user_id: string;
  filename: string;
  file_size: number;
  status: string;
  created_at: string;
}

export interface SummaryResponse {
  mode: string;
  content: string;
  sources: Array<{
    document: string | null;
    page: number | null;
  }>;
}

export interface QuizSource {
  document: string | null;
  page: number | null;
}

export interface QuizPublicQuestion {
  question: string;
  options: string[];
  source: QuizSource | null;
}

export interface QuizGenerateResponse {
  mode: string;
  quiz_id: number;
  questions: QuizPublicQuestion[];
  sources: QuizSource[];
}

export interface QuizAnswerItem {
  question_index: number;
  chosen_answer: string;
}

export type AttemptKind = "official" | "practice" | "late" | "demo";

export interface QuizAttemptResult {
  question: string;
  chosen_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation: string;
  source: QuizSource | null;
}

export interface QuizAttemptResponse {
  mode: string;
  quiz_id: number;
  score: number;
  total: number;
  percentage: number;
  results: QuizAttemptResult[];
  xp: number;
  attempt_kind?: AttemptKind | null;
  counts_toward_progress?: boolean;
}

export interface DSBlancQuestion {
  exercise_index: number;
  question: string;
  answer_type: "choice" | "open";
  options: string[];
  points: number;
  concepts: string[];
  source: QuizSource | null;
}

export interface DSBlancExamPublic {
  exam_id: number;
  module_id: number;
  mode: string;
  title: string;
  duration_minutes: number;
  difficulty: string;
  instructions: string;
  questions: DSBlancQuestion[];
  sources: QuizSource[];
  created_at: string;
}

export interface DSBlancExam {
  title: string;
  duration_minutes: number;
  difficulty: string;
  instructions: string;
  questions: DSBlancQuestion[];
}

export interface DSBlancResponse {
  exam_id: number;
  module_id: number;
  mode: string;
  exam: DSBlancExam;
  sources: QuizSource[];
  created_at: string;
}

export interface DSBlancAnswerItem {
  exercise_index: number;
  answer: string;
}

export interface DSBlancExerciseResult {
  exercise_index: number;
  status: "graded" | "manual_review";
  earned_points: number | null;
  possible_points: number;
  correct_elements: string[];
  missing_elements: string[];
  explanation: string;
  expected_answer: string;
  rubric: Array<{ criterion: string; points: number }>;
  source: QuizSource | null;
  weak_concepts: string[];
  recommended_activities: string[];
}

export interface DSBlancAttemptResponse {
  attempt_id: number;
  exam_id: number;
  status: "graded" | "manual_review";
  score: number | null;
  possible_points: number;
  percentage: number | null;
  manual_review_required: boolean;
  xp: number;
  answers: DSBlancAnswerItem[];
  results: DSBlancExerciseResult[];
  submitted_at: string;
  attempt_kind?: AttemptKind | null;
  counts_toward_progress?: boolean;
  is_late?: boolean;
  session_id?: number | null;
}

export interface DSBlancSession {
  session_id: number;
  exam_id: number;
  started_at: string;
  deadline_at: string;
  grace_seconds: number;
  server_now: string;
  seconds_remaining: number;
  submitted: boolean;
}

export interface DSBlancActiveSession {
  session: DSBlancSession | null;
}

export interface DSBlancProgress {
  exams: number;
  attempts: number;
  average_percentage: number;
  best_percentage: number;
}

export interface DSBlancGenerateRequest {
  difficulty: string;
  duration_minutes: number;
  num_questions: number;
  topics: string;
}

export interface ModuleProgress {
  module_id: number;
  quizzes: number;
  attempts: number;
  official_attempts?: number;
  practice_attempts?: number;
  demo_attempts?: number;
  average_percentage: number;
  best_percentage: number;
  ds_blanc_exams: number;
  ds_blanc_attempts: number;
  ds_blanc_official_attempts?: number;
  ds_blanc_practice_attempts?: number;
  ds_blanc_late_attempts?: number;
  ds_blanc_demo_attempts?: number;
  average_ds_blanc_percentage: number;
  best_ds_blanc_percentage: number;
}

export interface ModuleXP {
  module_id: number;
  total_xp: number;
  level: number;
  badges: string[];
  ds_blanc_xp: number;
  first_ds_blanc_completed: boolean;
}

export interface QuizAttemptRead {
  id: number;
  quiz_id: number;
  module_id: number;
  user_id: string;
  score: number;
  total: number;
  percentage: number;
  answers: QuizAnswerItem[];
  created_at: string;
  xp: number;
  attempt_kind?: AttemptKind | null;
  counts_toward_progress?: boolean;
  quiz_mode?: string | null;
}

export interface ExamCreateInput {
  title: string;
  exam_date: string;
  notes?: string;
}

export interface ExamRead {
  id: number;
  module_id: number;
  user_id: string;
  title: string;
  exam_date: string;
  notes: string;
  created_at: string;
}

export type StudyActivity = "learn" | "practice" | "review" | "final_review" | "mock_exam";

export type StudyTopicSource = "listed" | "ds_blanc" | "quiz" | "module";

export interface StudyPlanDay {
  topic: string;
  hours: number;
  date?: string | null;
  activity?: StudyActivity;
  reason?: string;
}

export interface StudyPlanTopic {
  topic: string;
  hours: number;
  sessions: number;
  source: StudyTopicSource | string;
}

export interface StudyPlan {
  module_id: number;
  exam_date: string;
  sessions: StudyPlanDay[];
  total_hours: number;
  days_until_exam?: number;
  topics?: StudyPlanTopic[];
  /** Set when the requested hours did not fit before the exam. */
  note?: string | null;
}

export interface DashboardPlanSession extends StudyPlanDay {
  activity: StudyActivity;
  reason: string;
  module_id: number;
  module_title: string;
  exam_title: string;
  exam_date: string;
  days_left: number;
}

export interface DashboardModuleEntry {
  module: Module;
  xp: ModuleXP;
  progress: ModuleProgress;
  exams: ExamRead[];
  attempts: QuizAttemptRead[];
}

export interface DashboardActivityItem {
  kind: "quiz" | "ds_blanc";
  module_id: number;
  module_title: string;
  title: string;
  score: number | null;
  possible: number;
  percentage: number | null;
  attempt_kind: AttemptKind | null;
  submitted_at: string;
}

export interface DashboardResponse {
  today: string;
  modules: DashboardModuleEntry[];
  recent_activity: DashboardActivityItem[];
  today_plan: DashboardPlanSession[];
}

export interface StudyPlanGenerateRequest {
  exam_date: string;
  available_hours: number;
  weak_topics: string;
  /** Client local date, so the plan starts on the student's today. */
  today?: string;
}
