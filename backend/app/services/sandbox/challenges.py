"""Curated multi-language live coding challenges with starter code and hidden test cases."""

from __future__ import annotations

from typing import Any

CHALLENGES: dict[str, dict[str, Any]] = {
    "two-sum": {
        "id": "two-sum",
        "title": "Two Sum Indices",
        "difficulty": "beginner",
        "expected_complexity": "O(n)",
        "description": (
            "Given a list of integers on line 1 (space-separated) and a target integer on line 2, "
            "print the two 0-based indices (smaller index first, space-separated) whose values add up to target."
        ),
        "starter_code": {
            "python": (
                "import sys\n"
                "lines = sys.stdin.read().strip().splitlines()\n"
                "nums = list(map(int, lines[0].split()))\n"
                "target = int(lines[1])\n"
                "seen = {}\n"
                "for i, n in enumerate(nums):\n"
                "    need = target - n\n"
                "    if need in seen:\n"
                "        print(seen[need], i)\n"
                "        break\n"
                "    seen[n] = i\n"
            ),
            "javascript": (
                "const fs = require('fs');\n"
                "const lines = fs.readFileSync(0, 'utf8').trim().split(/\\r?\\n/);\n"
                "const nums = lines[0].trim().split(/\\s+/).map(Number);\n"
                "const target = Number(lines[1].trim());\n"
                "const seen = new Map();\n"
                "for (let i = 0; i < nums.length; i++) {\n"
                "  const need = target - nums[i];\n"
                "  if (seen.has(need)) {\n"
                "    console.log(seen.get(need) + ' ' + i);\n"
                "    break;\n"
                "  }\n"
                "  seen.set(nums[i], i);\n"
                "}\n"
            ),
            "java": (
                "import java.util.*;\n"
                "public class Main {\n"
                "    public static void main(String[] args) {\n"
                "        Scanner sc = new Scanner(System.in);\n"
                "        String[] parts = sc.nextLine().trim().split(\"\\\\s+\");\n"
                "        int target = Integer.parseInt(sc.nextLine().trim());\n"
                "        Map<Integer, Integer> seen = new HashMap<>();\n"
                "        for (int i = 0; i < parts.length; i++) {\n"
                "            int n = Integer.parseInt(parts[i]);\n"
                "            if (seen.containsKey(target - n)) {\n"
                "                System.out.println(seen.get(target - n) + \" \" + i);\n"
                "                return;\n"
                "            }\n"
                "            seen.put(n, i);\n"
                "        }\n"
                "    }\n"
                "}\n"
            ),
            "cpp": (
                "#include <iostream>\n"
                "#include <sstream>\n"
                "#include <unordered_map>\n"
                "#include <vector>\n"
                "int main() {\n"
                "    std::string line; std::getline(std::cin, line);\n"
                "    std::istringstream iss(line);\n"
                "    std::vector<int> nums; int x;\n"
                "    while (iss >> x) nums.push_back(x);\n"
                "    int target; std::cin >> target;\n"
                "    std::unordered_map<int, int> seen;\n"
                "    for (int i = 0; i < (int)nums.size(); ++i) {\n"
                "        if (seen.count(target - nums[i])) {\n"
                "            std::cout << seen[target - nums[i]] << ' ' << i << '\\n';\n"
                "            return 0;\n"
                "        }\n"
                "        seen[nums[i]] = i;\n"
                "    }\n"
                "}\n"
            ),
        },
        "test_cases": [
            {"input": "2 7 11 15\n9\n", "expected": "0 1", "hidden": False},
            {"input": "3 2 4\n6\n", "expected": "1 2", "hidden": False},
            {"input": "-3 4 3 90\n0\n", "expected": "0 2", "hidden": True},
            {"input": "3 3\n6\n", "expected": "0 1", "hidden": True},
        ],
    },
    "valid-parentheses": {
        "id": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "intermediate",
        "expected_complexity": "O(n)",
        "description": (
            "Given a string containing only '(', ')', '{', '}', '[' and ']', "
            "print 'true' if the brackets are properly closed and nested, otherwise print 'false'."
        ),
        "starter_code": {
            "python": (
                "import sys\n"
                "s = sys.stdin.read().strip()\n"
                "pairs = {')': '(', '}': '{', ']': '['}\n"
                "stack = []\n"
                "ok = True\n"
                "for ch in s:\n"
                "    if ch in pairs.values():\n"
                "        stack.append(ch)\n"
                "    elif ch in pairs:\n"
                "        if not stack or stack.pop() != pairs[ch]:\n"
                "            ok = False\n"
                "            break\n"
                "print('true' if ok and not stack else 'false')\n"
            ),
            "javascript": (
                "const fs = require('fs');\n"
                "const s = fs.readFileSync(0, 'utf8').trim();\n"
                "const map = { ')': '(', '}': '{', ']': '[' };\n"
                "const st = [];\n"
                "let ok = true;\n"
                "for (const ch of s) {\n"
                "  if ('({['.includes(ch)) st.push(ch);\n"
                "  else if (st.pop() !== map[ch]) { ok = false; break; }\n"
                "}\n"
                "console.log(ok && st.length === 0 ? 'true' : 'false');\n"
            ),
            "java": (
                "import java.util.*;\n"
                "public class Main {\n"
                "    public static void main(String[] args) {\n"
                "        Scanner sc = new Scanner(System.in);\n"
                "        String s = sc.hasNextLine() ? sc.nextLine().trim() : \"\";\n"
                "        Deque<Character> st = new ArrayDeque<>();\n"
                "        boolean ok = true;\n"
                "        for (char c : s.toCharArray()) {\n"
                "            if (c == '(' || c == '{' || c == '[') st.push(c);\n"
                "            else {\n"
                "                if (st.isEmpty()) { ok = false; break; }\n"
                "                char top = st.pop();\n"
                "                if ((c == ')' && top != '(') || (c == '}' && top != '{') || (c == ']' && top != '[')) {\n"
                "                    ok = false; break;\n"
                "                }\n"
                "            }\n"
                "        }\n"
                "        System.out.println(ok && st.isEmpty() ? \"true\" : \"false\");\n"
                "    }\n"
                "}\n"
            ),
            "cpp": (
                "#include <iostream>\n"
                "#include <stack>\n"
                "#include <string>\n"
                "int main() {\n"
                "    std::string s; std::cin >> s;\n"
                "    std::stack<char> st;\n"
                "    bool ok = true;\n"
                "    for (char c : s) {\n"
                "        if (c == '(' || c == '{' || c == '[') st.push(c);\n"
                "        else {\n"
                "            if (st.empty()) { ok = false; break; }\n"
                "            char t = st.top(); st.pop();\n"
                "            if ((c==')' && t!='(') || (c=='}' && t!='{') || (c==']' && t!='[')) { ok = false; break; }\n"
                "        }\n"
                "    }\n"
                "    std::cout << ((ok && st.empty()) ? \"true\" : \"false\") << '\\n';\n"
                "}\n"
            ),
        },
        "test_cases": [
            {"input": "()[]{}\n", "expected": "true", "hidden": False},
            {"input": "(]\n", "expected": "false", "hidden": False},
            {"input": "{[()]}\n", "expected": "true", "hidden": True},
            {"input": "(((\n", "expected": "false", "hidden": True},
        ],
    },
    "longest-unique-substring": {
        "id": "longest-unique-substring",
        "title": "Longest Substring Without Repeats",
        "difficulty": "advanced",
        "expected_complexity": "O(n)",
        "description": (
            "Given a single line string s, print the length of the longest contiguous substring "
            "without repeating characters."
        ),
        "starter_code": {
            "python": (
                "import sys\n"
                "s = sys.stdin.read().rstrip('\\r\\n')\n"
                "last = {}\n"
                "left = 0\n"
                "best = 0\n"
                "for right, ch in enumerate(s):\n"
                "    if ch in last and last[ch] >= left:\n"
                "        left = last[ch] + 1\n"
                "    last[ch] = right\n"
                "    best = max(best, right - left + 1)\n"
                "print(best)\n"
            ),
            "javascript": (
                "const fs = require('fs');\n"
                "const s = fs.readFileSync(0, 'utf8').replace(/\\r?\\n$/, '');\n"
                "const last = new Map();\n"
                "let left = 0, best = 0;\n"
                "for (let r = 0; r < s.length; r++) {\n"
                "  if (last.has(s[r]) && last.get(s[r]) >= left) left = last.get(s[r]) + 1;\n"
                "  last.set(s[r], r);\n"
                "  best = Math.max(best, r - left + 1);\n"
                "}\n"
                "console.log(best);\n"
            ),
            "java": (
                "import java.util.*;\n"
                "public class Main {\n"
                "    public static void main(String[] args) {\n"
                "        Scanner sc = new Scanner(System.in);\n"
                "        String s = sc.hasNextLine() ? sc.nextLine() : \"\";\n"
                "        Map<Character, Integer> last = new HashMap<>();\n"
                "        int left = 0, best = 0;\n"
                "        for (int r = 0; r < s.length(); r++) {\n"
                "            char c = s.charAt(r);\n"
                "            if (last.containsKey(c) && last.get(c) >= left) left = last.get(c) + 1;\n"
                "            last.put(c, r);\n"
                "            best = Math.max(best, r - left + 1);\n"
                "        }\n"
                "        System.out.println(best);\n"
                "    }\n"
                "}\n"
            ),
            "cpp": (
                "#include <iostream>\n"
                "#include <string>\n"
                "#include <unordered_map>\n"
                "#include <algorithm>\n"
                "int main() {\n"
                "    std::string s; std::getline(std::cin, s);\n"
                "    std::unordered_map<char, int> last;\n"
                "    int left = 0, best = 0;\n"
                "    for (int r = 0; r < (int)s.size(); ++r) {\n"
                "        if (last.count(s[r]) && last[s[r]] >= left) left = last[s[r]] + 1;\n"
                "        last[s[r]] = r;\n"
                "        best = std::max(best, r - left + 1);\n"
                "    }\n"
                "    std::cout << best << '\\n';\n"
                "}\n"
            ),
        },
        "test_cases": [
            {"input": "abcabcbb\n", "expected": "3", "hidden": False},
            {"input": "bbbbb\n", "expected": "1", "hidden": False},
            {"input": "pwwkew\n", "expected": "3", "hidden": True},
            {"input": "abcdef\n", "expected": "6", "hidden": True},
        ],
    },
}


def list_public_challenges() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for ch in CHALLENGES.values():
        public_tests = [t for t in ch["test_cases"] if not t["hidden"]]
        result.append(
            {
                "id": ch["id"],
                "title": ch["title"],
                "difficulty": ch["difficulty"],
                "expected_complexity": ch["expected_complexity"],
                "description": ch["description"],
                "starter_code": ch["starter_code"],
                "sample_tests": public_tests,
                "total_tests": len(ch["test_cases"]),
            }
        )
    return result
