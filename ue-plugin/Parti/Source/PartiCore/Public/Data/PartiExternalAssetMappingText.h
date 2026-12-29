#pragma once

// Increment 158: WP-9 external-asset mapping panel text.
//
// Dependency-free mirror of parti.tectonic_kit
// parse_external_asset_mapping_text (no UE headers, only the
// standard library) so the host compiler can build it and the
// test suite can differential-test it against the Python
// contract. The panel text box and the backend client both
// parse through here: empty text is absent (no mapping field
// sent, payload unchanged), well-formed text is parsed_named,
// and any malformed line, duplicate semantic or malformed
// path makes the whole text invalid_named with every problem
// listed by line -- the caller must refuse to send rather
// than silently drop bad lines and compile with a partial
// mapping the user did not declare. Unknown semantics pass
// through; the backend application receipt names them per
// slot (increment 156). Parsing proves nothing about asset
// existence, licence or Lumen look.

#include <cctype>
#include <map>
#include <string>
#include <vector>

namespace PartiExternalAssetMappingText
{

struct FMappingTextError
{
	int Line = 0;
	std::string Text;
	std::string Problem;
};

struct FMappingTextReceipt
{
	// absent_empty_text | parsed_named | invalid_named
	std::string Status;
	// True only for parsed_named; absent and invalid both
	// carry no mapping, for opposite reasons the status names.
	bool bHasMapping = false;
	std::map<std::string, std::string> Mapping;
	std::vector<FMappingTextError> Errors;
	int SkippedBlankOrCommentLines = 0;
};

inline std::string Trim(const std::string& In)
{
	std::size_t Begin = 0;
	while (Begin < In.size()
		&& std::isspace(static_cast<unsigned char>(In[Begin])))
	{
		++Begin;
	}
	std::size_t End = In.size();
	while (End > Begin
		&& std::isspace(static_cast<unsigned char>(In[End - 1])))
	{
		--End;
	}
	return In.substr(Begin, End - Begin);
}

inline bool ContainsWhitespace(const std::string& In)
{
	for (char C : In)
	{
		if (std::isspace(static_cast<unsigned char>(C)))
		{
			return true;
		}
	}
	return false;
}

// Mirror of _asset_path_problem: empty string when the path
// is UE-object-path-shaped, else the named problem verbatim.
inline std::string AssetPathProblem(const std::string& Path)
{
	if (Trim(Path).empty())
	{
		return "path must be a non-empty string";
	}
	if (Path != Trim(Path) || ContainsWhitespace(Path))
	{
		return "path must not contain whitespace";
	}
	if (Path.empty() || Path[0] != '/')
	{
		return "path must be a UE object path starting with "
			"'/' (e.g. /Game/...), not a filesystem path";
	}
	if (Path.back() == '/' || Path.find("//") != std::string::npos)
	{
		return "path must not end with '/' or contain '//'";
	}
	int Segments = 0;
	std::size_t Pos = 0;
	while (Pos < Path.size())
	{
		const std::size_t Slash = Path.find('/', Pos);
		const std::size_t Len = (Slash == std::string::npos)
			? Path.size() - Pos : Slash - Pos;
		if (Len > 0)
		{
			++Segments;
		}
		if (Slash == std::string::npos)
		{
			break;
		}
		Pos = Slash + 1;
	}
	if (Segments < 2)
	{
		return "path needs at least a mount point and an "
			"asset name (e.g. /Game/M_Brick)";
	}
	return std::string();
}

inline FMappingTextReceipt Parse(const std::string& Text)
{
	FMappingTextReceipt Receipt;
	std::map<std::string, int> FirstLine;
	std::size_t Pos = 0;
	int LineNo = 0;
	while (Pos <= Text.size())
	{
		const std::size_t Newline = Text.find('\n', Pos);
		const bool bLast = Newline == std::string::npos;
		std::string Raw = bLast ? Text.substr(Pos)
			: Text.substr(Pos, Newline - Pos);
		if (!Raw.empty() && Raw.back() == '\r')
		{
			Raw.pop_back();
		}
		++LineNo;
		// Python splitlines() yields no trailing empty line
		// for text ending in a newline, and none for "".
		if (!(bLast && Raw.empty() && LineNo > 1)
			&& !(Text.empty() && LineNo == 1))
		{
			const std::string Line = Trim(Raw);
			if (Line.empty() || Line[0] == '#')
			{
				++Receipt.SkippedBlankOrCommentLines;
			}
			else if (Line.find('=') == std::string::npos)
			{
				Receipt.Errors.push_back({LineNo, Raw,
					"expected 'semantic = /Game/...' "
					"with an '=' separator"});
			}
			else
			{
				const std::size_t Eq = Line.find('=');
				const std::string Semantic =
					Trim(Line.substr(0, Eq));
				const std::string Path =
					Trim(Line.substr(Eq + 1));
				const std::string Problem =
					AssetPathProblem(Path);
				if (Semantic.empty()
					|| ContainsWhitespace(Semantic))
				{
					Receipt.Errors.push_back({LineNo, Raw,
						"semantic name must be one "
						"non-empty token without "
						"whitespace, got '"
						+ Semantic + "'"});
				}
				else if (!Problem.empty())
				{
					Receipt.Errors.push_back(
						{LineNo, Raw, Problem});
				}
				else if (Receipt.Mapping.count(Semantic))
				{
					Receipt.Errors.push_back({LineNo, Raw,
						"duplicate semantic '"
						+ Semantic
						+ "' (first declared on line "
						+ std::to_string(
							FirstLine[Semantic])
						+ "); refusing to silently "
						"keep either declaration"});
				}
				else
				{
					Receipt.Mapping[Semantic] = Path;
					FirstLine[Semantic] = LineNo;
				}
			}
		}
		if (bLast)
		{
			break;
		}
		Pos = Newline + 1;
	}
	if (!Receipt.Errors.empty())
	{
		Receipt.Status = "invalid_named";
		Receipt.bHasMapping = false;
	}
	else if (!Receipt.Mapping.empty())
	{
		Receipt.Status = "parsed_named";
		Receipt.bHasMapping = true;
	}
	else
	{
		Receipt.Status = "absent_empty_text";
		Receipt.bHasMapping = false;
	}
	return Receipt;
}

} // namespace PartiExternalAssetMappingText
