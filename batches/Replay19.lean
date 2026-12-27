import Lean

/- Lean 4.19 kernel replay for a closed list of freshly built project modules.
   Run from the build root. External imports, the toolchain, and the build
   process itself are trusted. This checks the logical content of the project. -/
open Lean

private def render (ns : Array Name) : Json :=
  toJson <| (ns.map Name.toString).qsort (· < ·)

private def localObject (m : Name) : System.FilePath :=
  (String.intercalate "/" (m.toString.splitOn ".") ++ ".olean")

def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let modules := args.map String.toName
  if modules.isEmpty || modules.eraseDups.length != modules.length then
    throw <| IO.userError "empty or repeated project module"
  let mut deps : Array Import := #[]
  let mut decls : Std.HashMap Name ConstantInfo := {}
  let mut skipped : NameSet := {}
  let mut stubs : Array Name := #[]
  let mut theorems := 0
  let mut repeated : Array Name := #[]
  for m in modules do
    -- Never accept a project object merely because a copy is on LEAN_PATH.
    let file := localObject m
    unless ← file.pathExists do throw <| IO.userError s!"missing local object: {m}"
    let (md, _) ← readModuleData file
    for dep in md.imports do
      unless dep.runtimeOnly || modules.contains dep.module || deps.any (·.module == dep.module) do
        if ← (localObject dep.module).pathExists then
          throw <| IO.userError s!"omitted local dependency: {dep.module}"
        deps := deps.push dep
    for ci in md.constants do
      let n := ci.name
      -- Lean 4.19 encodes some compiler specializations as *unsafe*
      -- axiomInfo stubs. These have no role in the kernel replay. Require
      -- a matching runtime body, no logical users, and report every stub.
      if let .axiomInfo _ := ci then
        let .str _ suffix := n | throw <| IO.userError s!"project axiom: {n}"
        let specialization := suffix.startsWith "_spec_" &&
          (suffix.drop 6).toNat?.isSome && (n.toString.splitOn "._at.").length > 1
        -- Extracted lambda bodies have *both* compiler stages. Never allow
        -- a safe axiom or a logical reference to a skipped runtime stub.
        let lifted := suffix.startsWith "_elambda_" && (suffix.drop 9).toNat?.isSome
        unless ci.isUnsafe && n.isInternal && (specialization || lifted) do
          throw <| IO.userError s!"project axiom: {n}"
        stubs := stubs.push n
      if skipped.contains n then throw <| IO.userError s!"unsafe name collision: {n}"
      if ci.isUnsafe || ci.isPartial then
        if let .thmInfo _ := ci then throw <| IO.userError s!"unsupported theorem: {n}"
        if decls.contains n then throw <| IO.userError s!"unsafe name collision: {n}"
        skipped := skipped.insert n
      else if let some prev := decls[n]? then
        -- Sibling modules can emit the same equation theorem.
        match prev, ci with
        | .thmInfo old, .thmInfo fresh =>
          unless old.levelParams == fresh.levelParams && old.all == fresh.all &&
                 old.type == fresh.type && old.value == fresh.value do
            throw <| IO.userError s!"conflicting theorem: {n}"
          repeated := repeated.push n
        | _, _ => throw <| IO.userError s!"duplicate declaration: {n}"
      else
        if let .thmInfo _ := ci then theorems := theorems + 1
        decls := decls.insert n ci
  if theorems == 0 then throw <| IO.userError "no project theorem"
  for n in stubs do
    if (n.toString.splitOn "._elambda_").length > 1 then
      unless skipped.contains (.str n "_cstage1") do
        throw <| IO.userError s!"missing stage one: {n}"
    unless skipped.contains (.str n "_cstage2") do
      throw <| IO.userError s!"unpaired unsafe axiom: {n}"

  let base ← importModules deps {} 0
  for m in base.header.moduleNames do
    if modules.contains m then throw <| IO.userError s!"project import in base: {m}"
    if ← (localObject m).pathExists then throw <| IO.userError s!"local import in base: {m}"
  for (n, ci) in decls do
    if base.contains n then throw <| IO.userError s!"already in base: {n}"
    for ref in ci.getUsedConstantsAsSet do
      if skipped.contains ref then throw <| IO.userError s!"{n} references skipped {ref}"
  let mut checked := base
  if modules.contains `Lotto then
    -- Private auxiliaries may have the same normalized elaborator name
    -- across modules. Retain the kernel environment, resetting only
    -- elaborator bookkeeping after each topologically ordered module.
    for m in modules do
      let (md, _) ← readModuleData (localObject m)
      let mut part : Std.HashMap Name ConstantInfo := {}
      for ci in md.constants do
        if ci.isUnsafe || ci.isPartial then continue
        if (checked.toKernelEnv.find? ci.name).isSome then continue
        part := part.insert ci.name ci
      let next ← Environment.replay part checked
      checked := Environment.ofKernelEnv next.toKernelEnv
  else
    checked ← Environment.replay decls base
  let names := decls.keys
  for n in names do
    unless (checked.toKernelEnv.find? n).isSome do throw <| IO.userError s!"missing after replay: {n}"
  -- A shared visited set avoids rescanning the external imports for each root.
  let audit : CollectAxioms.M Unit := names.forM CollectAxioms.collect
  let (_, report) := (audit.run checked).run {}
  for ax in report.axioms do
    unless [`propext, `Classical.choice, `Quot.sound].contains ax do
      throw <| IO.userError s!"unexpected axiom: {ax}"
  IO.println <| Json.compress <| Json.mkObj [
    ("modules", toJson modules.length), ("module_names", render modules.toArray),
    ("direct_external_imports", render (deps.map (·.module))),
    ("base_modules", toJson base.header.moduleNames.size),
    ("declarations", toJson decls.size), ("theorems", toJson theorems),
    ("entries", toJson (decls.size + repeated.size)),
    ("identical_repeats", toJson repeated.size), ("repeated_names", render repeated),
    ("axioms", render report.axioms),
    ("unsafe_specialization_stubs", render stubs),
    ("names", render names.toArray), ("skipped", render skipped.toList.toArray)]
