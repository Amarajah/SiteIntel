export default function Home() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-navy-blue mb-4">
          Welcome to SiteIntel
        </h1>
        <p className="text-gray-600 mb-8">
          AI-powered SEO analysis and insights
        </p>
        <a href="/login" className="btn btn-primary px-6 py-2 transition-all duration-200
            bg-(--navy-blue) text-white border-2 border-(--navy-blue)
            rounded-full hover:bg-transparent hover:text-(--navy-blue) hover:scale-105"
        >
          Get Started
        </a>
      </div>
    </div>
  );
}