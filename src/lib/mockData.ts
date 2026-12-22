import {
  DocumentItem,
  MetricCardData,
  RevisionTaskItem,
  QuizItem,
  FlashcardDeck,
  ChatMessage,
  YouTubeVideoSummary,
  UserProfile,
} from '@/types';

export const DEMO_USER_PROFILE: UserProfile = {
  name: 'Alex Morgan',
  email: 'alex.morgan@university.edu',
  institution: 'Department of Computer Science & Biology',
  major: 'Computational Neuroscience',
  targetDailyMinutes: 90,
  defaultDifficulty: 'Medium',
  emailNotifications: true,
  spacedRepetitionAlerts: true,
};

export const DEMO_METRICS: MetricCardData[] = [
  {
    id: 'm1',
    label: 'Total Study Time',
    value: '14.5 hrs',
    change: '+2.4 hrs from last week',
    changeType: 'positive',
    period: 'Sample Demo Data',
    iconName: 'Clock',
  },
  {
    id: 'm2',
    label: 'Indexed Documents',
    value: '8 Documents',
    change: '+3 new this week',
    changeType: 'positive',
    period: 'Sample Demo Data',
    iconName: 'FileText',
  },
  {
    id: 'm3',
    label: 'Quizzes Completed',
    value: '19 Quizzes',
    change: '87% avg. accuracy',
    changeType: 'positive',
    period: 'Sample Demo Data',
    iconName: 'Award',
  },
  {
    id: 'm4',
    label: 'Retention Mastery',
    value: '91%',
    change: '+4% retention rate',
    changeType: 'positive',
    period: 'Sample Demo Data',
    iconName: 'TrendingUp',
  },
];

export const DEMO_DOCUMENTS: DocumentItem[] = [
  {
    id: 'doc-1',
    title: 'Principles of Neural Information Processing - Chapter 4',
    type: 'pdf',
    fileSize: '4.8 MB',
    pageCount: 38,
    dateAdded: '2 hours ago',
    status: 'ready',
    tags: ['Neuroscience', 'Biophysics', 'Exam Prep'],
    summarySnippet:
      'Covers synaptic plasticity, spike-timing-dependent plasticity (STDP), and mathematical models of long-term potentiation in mammalian neocortex.',
    keyTopics: ['STDP Mechanisms', 'Hebbian Learning', 'Axonal Conduction Velocity'],
  },
  {
    id: 'doc-2',
    title: 'MIT 6.006: Introduction to Algorithms - Dynamic Programming',
    type: 'youtube',
    duration: '48m 15s',
    dateAdded: 'Yesterday',
    status: 'ready',
    tags: ['Algorithms', 'CS', 'Midterm'],
    summarySnippet:
      'Lecture breakdown on Bellman equations, memoization vs bottom-up tabulation, and solving the 0/1 Knapsack problem with runtime analysis.',
    keyTopics: ['DAG Shortest Path', 'Subproblem Overlap', 'Tabulation Cache'],
  },
  {
    id: 'doc-3',
    title: 'Organic Chemistry II: Carbonyl Condensation Mechanisms',
    type: 'pdf',
    fileSize: '12.1 MB',
    pageCount: 52,
    dateAdded: '3 days ago',
    status: 'ready',
    tags: ['Chemistry', 'Pre-Med'],
    summarySnippet:
      'Comprehensive study notes on aldol additions, Claisen condensations, Michael additions, and Robinson annulation synthesis pathways.',
    keyTopics: ['Enolate Resonance', 'Aldol Dehydration', 'Dieckmann Cyclization'],
  },
  {
    id: 'doc-4',
    title: 'Stanford CS229: Supervised Learning & Gradient Descent',
    type: 'youtube',
    duration: '1h 14m',
    dateAdded: '5 days ago',
    status: 'ready',
    tags: ['Machine Learning', 'Linear Algebra'],
    summarySnippet:
      'Analysis of batch vs stochastic gradient descent, convex optimization landscapes, learning rate schedules, and cross-entropy loss formulation.',
    keyTopics: ['Cost Landscapes', 'Learning Rate Decay', 'Normal Equations'],
  },
  {
    id: 'doc-5',
    title: 'Cellular & Molecular Immunology - Cytokine Signaling',
    type: 'pdf',
    fileSize: '6.4 MB',
    pageCount: 29,
    dateAdded: '1 week ago',
    status: 'ready',
    tags: ['Immunology', 'Biology'],
    summarySnippet:
      'Overview of JAK-STAT signaling pathways, interferon-gamma effector mechanisms, and interleukin cascade regulation.',
    keyTopics: ['JAK-STAT Cascades', 'T-Helper Polarization', 'Immune Checkpoints'],
  },
];

export const DEMO_REVISION_TASKS: RevisionTaskItem[] = [
  {
    id: 'task-1',
    title: 'Review Chapter 4 Synaptic Plasticity Summary',
    subject: 'Neural Processing',
    dueDate: 'Today at 5:00 PM',
    priority: 'high',
    completed: false,
    estimatedMinutes: 20,
  },
  {
    id: 'task-2',
    title: 'Spaced Repetition: Carbonyl Condensation Flashcards (24 cards)',
    subject: 'Organic Chemistry',
    dueDate: 'Today at 8:30 PM',
    priority: 'high',
    completed: false,
    estimatedMinutes: 15,
  },
  {
    id: 'task-3',
    title: 'Practice Quiz: Dynamic Programming Memoization (10 Qs)',
    subject: 'Algorithms 6.006',
    dueDate: 'Tomorrow',
    priority: 'medium',
    completed: false,
    estimatedMinutes: 25,
  },
  {
    id: 'task-4',
    title: 'Review YouTube Key Takeaways: Gradient Descent CS229',
    subject: 'Machine Learning',
    dueDate: 'Thursday',
    priority: 'low',
    completed: true,
    estimatedMinutes: 15,
  },
  {
    id: 'task-5',
    title: 'Cytokine Signaling Path Concept Check',
    subject: 'Immunology',
    dueDate: 'Friday',
    priority: 'medium',
    completed: true,
    estimatedMinutes: 30,
  },
];

export const DEMO_QUIZZES: QuizItem[] = [
  {
    id: 'quiz-1',
    title: 'Neural Plasticity & STDP Mastery Check',
    documentTitle: 'Principles of Neural Information Processing - Chapter 4',
    questionCount: 5,
    difficulty: 'Medium',
    bestScore: 92,
    lastAttemptDate: 'Yesterday',
    questions: [
      {
        id: 'q1',
        question:
          'In Spike-Timing-Dependent Plasticity (STDP), what timing condition typically induces Long-Term Potentiation (LTP)?',
        options: [
          'Pre-synaptic spike occurs within 20ms before post-synaptic spike',
          'Post-synaptic spike precedes pre-synaptic spike by 50ms',
          'Pre-synaptic and post-synaptic neurons fire completely asynchronously',
          'Spike timing has no correlation with synaptic weight modification',
        ],
        correctIndex: 0,
        explanation:
          'LTP occurs when the presynaptic spike arrives shortly before the postsynaptic spike (causal timing window, typically within 10-20ms).',
      },
      {
        id: 'q2',
        question:
          'Which ion acts as the primary secondary messenger triggering intracellular LTP cascades through NMDA receptors?',
        options: ['Sodium (Na+)', 'Calcium (Ca2+)', 'Potassium (K+)', 'Chloride (Cl-)'],
        correctIndex: 1,
        explanation:
          'Magnesium unblock of NMDA receptors permits Ca2+ influx, which activates CaMKII and downstream phosphorylation cascades.',
      },
      {
        id: 'q3',
        question: 'What is the principal computational advantage of sparse coding in hippocampal CA3 networks?',
        options: [
          'Minimizes metabolic ATP consumption while maximizing pattern separation',
          'Eliminates the need for inhibitory interneurons',
          'Increases thermal dissipation across dendritic branches',
          'Prevents retrograde messenger release',
        ],
        correctIndex: 0,
        explanation:
          'Sparse coding reduces energetic cost and dramatically reduces overlap between stored memory patterns (pattern separation).',
      },
    ],
  },
  {
    id: 'quiz-2',
    title: 'Dynamic Programming & Memoization',
    documentTitle: 'MIT 6.006: Introduction to Algorithms',
    questionCount: 8,
    difficulty: 'Hard',
    bestScore: 85,
    lastAttemptDate: '2 days ago',
    questions: [
      {
        id: 'dp1',
        question:
          'What are the two foundational properties required for a problem to be solved via Dynamic Programming?',
        options: [
          'Optimal substructure and overlapping subproblems',
          'Greedy choice property and divide-and-conquer recurrences',
          'Polynomial memory bound and strictly monotone functions',
          'Direct acyclic edges and constant leaf depth',
        ],
        correctIndex: 0,
        explanation:
          'Dynamic programming applies when the problem exhibits optimal substructure (optimal solution contains optimal sub-solutions) and overlapping subproblems.',
      },
    ],
  },
];

export const DEMO_FLASHCARDS: FlashcardDeck = {
  id: 'deck-1',
  title: 'Organic Chemistry: Reaction Mechanisms & Enolates',
  documentTitle: 'Organic Chemistry II: Carbonyl Condensation Mechanisms',
  cardCount: 6,
  cards: [
    {
      id: 'fc-1',
      front: 'What base is typically used to ensure complete, irreversible formation of a kinetic enolate?',
      back: 'Lithium diisopropylamide (LDA) at low temperatures (-78°C) under sterically hindered conditions.',
      category: 'Enolate Chemistry',
      masteryLevel: 'mastered',
    },
    {
      id: 'fc-2',
      front: 'What distinguishes an Aldol Addition product from an Aldol Condensation product?',
      back: 'An Aldol addition yields a β-hydroxy carbonyl compound, whereas condensation involves subsequent dehydration to form an α,β-unsaturated carbonyl.',
      category: 'Aldol Reactions',
      masteryLevel: 'learning',
    },
    {
      id: 'fc-3',
      front: 'What is a Dieckmann Cyclization?',
      back: 'An intramolecular Claisen condensation where a diester reacts with base to form a cyclic β-keto ester.',
      category: 'Condensations',
      masteryLevel: 'learning',
    },
    {
      id: 'fc-4',
      front: 'What is the nucleophile in a standard Michael Addition?',
      back: 'An enolate of a soft nucleophile, typically an enolizable compound with two electron-withdrawing groups (e.g., malonic ester).',
      category: 'Conjugate Additions',
      masteryLevel: 'new',
    },
  ],
};

export const DEMO_CHAT_MESSAGES: ChatMessage[] = [
  {
    id: 'c1',
    sender: 'user',
    text: 'Can you summarize how Spike-Timing-Dependent Plasticity (STDP) works according to Chapter 4 of my Neural Processing document?',
    timestamp: '10:14 AM',
  },
  {
    id: 'c2',
    sender: 'ai',
    text: "Based on Chapter 4 (pages 14–19) of *Principles of Neural Information Processing*, **Spike-Timing-Dependent Plasticity (STDP)** is an asymmetric form of Hebbian synaptic learning where the relative timing between pre- and post-synaptic action potentials determines whether the connection strengthens or weakens:\n\n1. **Long-Term Potentiation (LTP)**: If the pre-synaptic neuron fires **0 to 20 ms before** the post-synaptic neuron (causal sequence), calcium influx via NMDA receptors induces synaptic strengthening.\n2. **Long-Term Depression (LTD)**: If the post-synaptic neuron fires **before** the pre-synaptic neuron (anti-causal sequence), lower-amplitude calcium flux activates protein phosphatases, weakening the synapse.\n\nThis mechanism enables neural circuits to self-organize temporal sequence representations and directional predictive codes.",
    timestamp: '10:15 AM',
    citations: [
      {
        documentTitle: 'Principles of Neural Information Processing - Chapter 4',
        pageOrTimestamp: 'Page 16, Section 4.2',
        excerpt:
          'Synaptic modification Δw depends precisely on interval Δt = t_post - t_pre with an asymmetric exponential kernel.',
      },
    ],
  },
  {
    id: 'c3',
    sender: 'user',
    text: 'What is the key experimental evidence cited regarding NMDA receptor blockade?',
    timestamp: '10:17 AM',
  },
  {
    id: 'c4',
    sender: 'ai',
    text: 'The text highlights that perfusion with the competitive NMDA antagonist **APV (DL-2-amino-5-phosphonovaleric acid)** completely abolishes both the potentiation window and the depression window in hippocampal slice preparations (Page 18).\n\nThis confirms that NMDA receptor voltage-dependent magnesium unblocking acts as the indispensable coincidence detector for temporal contingency.',
    timestamp: '10:18 AM',
    citations: [
      {
        documentTitle: 'Principles of Neural Information Processing - Chapter 4',
        pageOrTimestamp: 'Page 18, Fig 4.5',
        excerpt:
          'Application of 50 μM APV completely suppresses associative plasticity across CA3-CA1 pyramidal synapses.',
      },
    ],
  },
];

export const DEMO_YOUTUBE_VIDEOS: YouTubeVideoSummary[] = [
  {
    id: 'yt-1',
    title: 'MIT 6.006: Introduction to Algorithms - Lecture 19: Dynamic Programming I',
    channelName: 'MIT OpenCourseWare',
    videoUrl: 'https://www.youtube.com/watch?v=OQ5jsbhAv_M',
    duration: '48m 15s',
    publishedDate: 'Fall Semester',
    summary:
      'Prof. Erik Demaine introduces Dynamic Programming as careful brute force with memoization. The lecture contrasts recursion with memoization against bottom-up topological tabulation on directed acyclic subproblem graphs.',
    keyTakeaways: [
      'DP is essentially recursion plus memorization (memoization) or topological order evaluation.',
      'Five-step DP recipe: 1. Define subproblems, 2. Guess part of solution, 3. Relate subproblem solutions (recurrence), 4. Recurse & memoize or build bottom-up table, 5. Solve original problem.',
      'Runtime equals (Number of subproblems) × (Time spent per subproblem).',
      'Fibonacci numbers compute in O(n) time using O(1) space rather than exponential O(2^n).',
    ],
    timestamps: [
      { time: '00:00', label: 'Lecture Outline & Motivation' },
      { time: '07:20', label: 'Fibonacci numbers & the naive tree explosion' },
      { time: '18:45', label: 'Memoization technique & call stack cache' },
      { time: '31:10', label: 'Shortest paths in Directed Acyclic Graphs' },
      { time: '41:00', label: 'Summary of the 5-step recipe' },
    ],
  },
  {
    id: 'yt-2',
    title: 'Stanford CS229: Machine Learning - Gradient Descent & Cost Functions',
    channelName: 'Stanford Online',
    videoUrl: 'https://www.youtube.com/watch?v=4b4MUYve_U8',
    duration: '1h 14m',
    publishedDate: 'Academic Series',
    summary:
      'Andrew Ng covers the mathematical foundation of continuous parameter estimation using gradient descent, discussing learning rate choice, feature normalization, and analytical normal equations.',
    keyTakeaways: [
      'Gradient descent iterates parameter vectors in the direction opposite to the loss gradient vector.',
      'Feature normalization (z-score scaling) ensures spherical contour ellipses for faster orthogonal convergence.',
      'Batch gradient descent computes all training points per step; stochastic gradient descent processes single random samples.',
    ],
    timestamps: [
      { time: '00:00', label: 'Introduction to Supervised Learning' },
      { time: '14:20', label: 'Ordinary Least Squares cost function derivation' },
      { time: '35:10', label: 'Gradient update rules and step size α' },
      { time: '58:00', label: 'Matrix vectorization and Normal equations' },
    ],
  },
];
