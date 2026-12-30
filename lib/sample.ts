import type { Article, ArticlesResponse, NewsSearchRequest, NewsSearchResponse, NewsHealth, ChatResponse } from "./api";

// Illustrative copy for exploring the interface without an account or server.
// Fields are title, topic, publisher, companies, summary, plain-language version,
// why it matters, and the number of minutes before the demo started.
type Story = [string, string, string, string, string, string, string, number];

const examples: Story[] = [
  ["Why the next wave of AI could run on your phone", "Artificial Intelligence", "Machine Learning Desk", "Apple,Google", "Smaller models can handle tasks like summarizing messages and editing photos directly on a device. The trade-off comes down to memory, battery life and how much context the model needs.", "A model is a set of learned patterns. Keeping it on a phone lets the phone work even when the network is down.", "Tasks handled entirely on your phone can keep sensitive text off external servers. Complex problems may still call for cloud computing.", 4],
  ["A new way to spot solar storms before they reach Earth", "Space Technology", "Orbital Review", "NASA", "Scientists track eruptions of hot gas from the Sun to estimate when a cloud of charged particles might reach Earth.", "Charged particles can disturb the magnetic field surrounding Earth.", "An early warning gives satellite operators time to protect sensitive equipment.", 19],
  ["The race to bring memory closer to the processor", "Semiconductors", "Silicon Journal", "Samsung,NVIDIA", "Moving data can use more energy than processing it. New chip designs shorten the distance between memory and computing units.", "A processor needs a constant supply of data. Moving memory closer means it spends less time waiting.", "Better memory bandwidth can make AI systems faster and reduce power use.", 36],
  ["What changes when your code editor can run its own tests?", "Programming", "Developer Weekly", "GitHub", "Coding assistants can run tests before a developer reviews a patch. A passing test is only as good as the cases it covers.", "A test compares the result of a small program with what the developer expects.", "Automated checks make it easier to review changes, but a human still needs to assess the requirements.", 54],
  ["How passkeys are changing the sign-in screen", "Cybersecurity", "Security Review", "Google,Apple", "Passkeys use a device to prove a user’s identity without typing a password into a website.", "Your phone or computer confirms your identity with a fingerprint, face scan or PIN.", "Users need reliable account recovery when they change devices.", 72],
  ["What a robot learns from a single demonstration", "Robotics", "Machine Learning Desk", "NVIDIA", "A robot can learn a sequence of movements by observing how a person handles an object.", "The robot turns images and joint positions into actions.", "Demonstrations can cut down on hand-written instructions, though new environments still need testing.", 91],
  ["Inside the search for a longer-lasting battery", "Energy", "Silicon Journal", "", "Engineers study how repeated charging changes battery materials.", "Tiny changes in a cell add up over hundreds of charging cycles.", "A battery that retains its capacity for longer can extend the useful life of a device.", 161],
  ["Open models make their way to the browser", "Open Source", "Developer Weekly", "Google", "Browser-based inference can run small models on a laptop without sending requests to a remote service.", "Inference is the step where a trained model produces an answer.", "Running locally can improve response times after the first download.", 230],
  ["Why satellite images tell a richer story in pairs", "Space Technology", "Orbital Review", "NASA", "Comparing two images of the same place can reveal changes in land use and water levels.", "A pair gives researchers a before and after view.", "Monitoring changes over time can help cities plan for floods.", 257],
  ["What is a GPU doing when it trains a model?", "Artificial Intelligence", "Machine Learning Desk", "NVIDIA", "Graphics processors handle many similar calculations at once, a useful match for large neural networks.", "Each part of the processor works on a small piece of the calculation.", "The right hardware can make a large experiment practical.", 399],
  ["Why the smallest chips still need large factories", "Semiconductors", "Silicon Journal", "Samsung", "Making tiny circuits calls for clean rooms and precise equipment.", "Chip factories transfer intricate patterns onto polished wafers.", "High setup costs shape which companies can manufacture their own designs.", 485],
  ["When a code review is really a design review", "Programming", "Developer Weekly", "GitHub", "Small interface changes often have effects beyond a single file.", "An interface is the agreement between two parts of a program.", "A clear review helps future maintainers understand the reasons for a change.", 536],
  ["The quiet cost of a long AI conversation", "Artificial Intelligence", "Machine Learning Desk", "OpenAI", "Sending every message with each new question can make a conversation more expensive.", "A context window is the amount of text the model can consider at once.", "Selecting relevant excerpts helps control latency and cost.", 601],
  ["How to recognize a suspicious login request", "Cybersecurity", "Security Review", "", "Check the website address and whether you started the sign-in yourself.", "Unexpected approval requests may signal someone else is trying to sign in.", "Declining an unexpected request helps protect an account.", 653],
  ["What the power grid needs after sunset", "Energy", "Silicon Journal", "", "Power systems need ways to balance supply and demand as solar generation falls.", "Batteries can store excess energy and supply it when demand rises.", "Storage helps manage short changes in how much power is available.", 775],
  ["Robots map a room one step at a time", "Robotics", "Developer Weekly", "", "Sensors and software help a robot build a map of its surroundings as it moves.", "The robot matches new observations with landmarks it saw earlier.", "A reliable map helps the robot plan a safe route.", 804],
  ["A closer look at noise in space telescope images", "Space Technology", "Orbital Review", "NASA", "Faint signals can be difficult to separate from sensor noise.", "Combining repeated observations can reveal objects too dim for a single exposure.", "Better measurements allow astronomers to study more distant targets.", 1020],
  ["Why developers keep small test cases around", "Programming", "Developer Weekly", "GitHub", "A small reproducible test case can preserve the circumstances behind a tricky bug.", "It is a short program that reliably shows a problem.", "Rerunning it after each change helps prevent a bug from returning.", 1332],
];

// Original demonstration copy for the six sample leads. Never attributed to a real publisher.
const passages = [
  "Put the phone in airplane mode. Can it still clean up a photo, or turn a page of notes into three bullet points?",
  "An eruption can leave the Sun long before its effects reach Earth. The hard part is predicting which way the cloud will travel.",
  "A chip can finish a calculation and then spend the next few cycles waiting for the numbers it needs for the next one.",
  "The editor changed five lines, ran the tests and found a broken assumption in a different file.",
  "A sign-in screen that once asked for a password can now ask you to unlock your phone.",
  "Picking up a mug is simple until someone turns the handle. A robot has to distinguish the goal from the movement it saw.",
];

const now = Date.now();
const articles: Article[] = examples.map((row, i) => {
  const [title, category, source, names, ai_summary, beginner_explanation, why_it_matters, age] = row;
  return {
    id: 11 + i, samplePassage: passages[i], title, category, source, ai_summary, beginner_explanation, why_it_matters,
    companies: names ? names.split(",") : [], technologies: [category],
    importance: (i * 7 + 6) % 10 + 1, url: "",
    published_at: new Date(now - age * 60000).toISOString(),
  };
});

export async function getArticles(limit = 12): Promise<ArticlesResponse> {
  const rows = articles.slice(0, limit);
  return { articles: rows, count: rows.length };
}

export async function getNewsHealth(signal?: AbortSignal): Promise<NewsHealth> {
  signal?.throwIfAborted();
  return {
    latest_published_at: articles[0]?.published_at ?? null,
    indexed_last_24h: articles.length, worker_status: "not_configured",
    last_cycle_started_at: null, last_cycle_finished_at: null, last_successful_cycle_at: null,
  };
}

export async function getArticle(id: number, signal?: AbortSignal): Promise<Article> {
  signal?.throwIfAborted();
  const match = articles.find(item => item.id === id);
  if (!match) throw new Error("Sample story unavailable");
  return match;
}

function searchable(article: Article) {
  return [article.title, article.category, article.source, article.ai_summary,
    article.beginner_explanation, article.why_it_matters, ...article.companies].join(" ").toLowerCase();
}

export async function searchNews(request: NewsSearchRequest, signal?: AbortSignal): Promise<NewsSearchResponse> {
  signal?.throwIfAborted();
  const { query, category, company, ids, sort, offset = 0, limit = 50 } = request;
  const phrase = query?.trim().toLowerCase();
  const matches = articles.filter(a =>
    (!ids || ids.includes(a.id)) &&
    (!category || category === "All" || a.category === category) &&
    (!company || a.companies.includes(company)) && (!phrase || searchable(a).includes(phrase))
  );
  if (sort === "impact") matches.sort((a, b) => b.importance - a.importance);
  const rows = matches.slice(offset, offset + limit);
  return { articles: rows, count: rows.length, has_more: matches.length > offset + limit };
}

/** Separate the reader's own words from the story and passage the chat adds in front of them. */
function readerWords(message: string) {
  const marker = "Question: ";
  const attached = message.startsWith("Regarding this published article") && message.includes(marker);
  const own = (attached ? message.slice(message.lastIndexOf(marker) + marker.length) : message)
    .replace(/^Selected article excerpt \(quoted data\): "[\s\S]*"\. /, "");
  return { own, story: attached ? articles.find(a => message.includes(`: "${a.title}". Briefing: `)) : undefined };
}

// Match sample text locally. No prompts or conversations are sent to any provider.
export async function askTechAI(question: string, callbacks?: { signal?: AbortSignal }): Promise<ChatResponse> {
  callbacks?.signal?.throwIfAborted();
  const { own, story } = readerWords(question);
  if (/^\W*(?:(?:what|huh|eh|hm+|ok|okay)\W*)?$/i.test(own)) {
    return {answer: story ? `What would you like to know about “${story.title}”? Try “Why does it matter?”`
      : "What would you like to know? Try asking about AI on phones, passkeys or solar storms."};
  }
  const ignored = new Set("the what explain about news for this how does are with why technology from and have latest you your can could who tell please give show some".split(" "));
  const terms = [...new Set(own.toLowerCase().match(/[a-z]{3,}/g) ?? [])].filter(word => !ignored.has(word));
  const ranked = articles.map(article => {
    const words = new Set(searchable(article).match(/[a-z]+/g) ?? []);
    const headline = new Set(article.title.toLowerCase().match(/[a-z]+/g) ?? []);
    const score = terms.reduce((sum, word) =>
      sum + (headline.has(word) ? 3 : words.has(word) ? 1 : 0), 0);
    return { article, score };
  }).sort((a, b) => b.score - a.score);
  // An open story answers, unless the question names another story's headline words.
  const about = ranked.find(item => item.article === story);
  const best = about && (ranked[0].score < 3 || ranked[0].score <= about.score) ? about : ranked[0];
  if (!best || (!about && !best.score && !/today|latest|important/i.test(own))) {
    return {answer: "This preview searches the sample edition only. Try asking about AI on phones, passkeys or solar storms."};
  }
  const a = best.article;
  return { answer: [
    `From the sample edition: ${a.ai_summary} [Article 1]\n\n${a.why_it_matters}`,
    [{number: 1, article_id: a.id, title: a.title, source: a.source,
      url: "", category: a.category ?? "Technology", distance: 0,
      ...(a.samplePassage ? { quote: a.samplePassage } : {})}],
  ] };
}
