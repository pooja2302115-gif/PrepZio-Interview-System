export function AnalysisLoading() {
  return (
    <div className="flex flex-col items-center justify-center p-8">
      <div className="h-12 w-12 animate-spin rounded-full border-4 border-purple-500 border-t-transparent"></div>

      <h2 className="mt-4 text-lg font-semibold">
        Analyzing Your Resume
      </h2>

      <p className="mt-2 text-sm text-gray-400">
        Please wait while PrepZio analyzes your skills and experience...
      </p>
    </div>
  );
}