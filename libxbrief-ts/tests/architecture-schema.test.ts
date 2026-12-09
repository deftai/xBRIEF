import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, test } from "vitest";
import { z } from "zod";

import {
  ArchitectureSchema,
  ReferenceApplicationSchema,
  STATE_CLASSIFICATIONS,
  StateSurfaceSchema,
  SystemOfRecordSchema,
  XBriefDocumentSchema,
} from "../src/index.js";

type Json = Record<string, unknown>;

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(here, "..", "..");

function readJson(...segments: string[]): Json {
  return JSON.parse(readFileSync(join(repoRoot, ...segments), "utf8")) as Json;
}

// `architecture` lands in the current schema version only.
const schemaFiles = ["xbrief-core.schema.json", "xbrief-core-0.8.schema.json"];

function defsOf(schemaFile: string): Record<string, Json> {
  return readJson("schemas", schemaFile).$defs as Record<string, Json>;
}

function shapeOf(schema: Json): { properties: string[]; required: string[] } {
  return {
    properties: Object.keys((schema.properties ?? {}) as Json).sort(),
    required: [...((schema.required ?? []) as string[])].sort(),
  };
}

const zodMirrors: Array<[string, z.ZodType]> = [
  ["Architecture", ArchitectureSchema],
  ["SystemOfRecord", SystemOfRecordSchema],
  ["StateSurface", StateSurfaceSchema],
  ["ReferenceApplication", ReferenceApplicationSchema],
];

function example(): Json {
  return readJson("examples", "system-of-record-plan.xbrief.json");
}

function systemOfRecord(doc: Json): Json {
  return ((doc.plan as Json).architecture as Json).systemOfRecord as Json;
}

function firstSurface(doc: Json): Json {
  return (systemOfRecord(doc).stateSurfaces as Json[])[0] as Json;
}

const invalidMutations: Array<[string, (doc: Json) => void]> = [
  ["empty stateSurfaces", (d) => void (systemOfRecord(d).stateSurfaces = [])],
  ["missing stateSurfaces", (d) => void delete systemOfRecord(d).stateSurfaces],
  ["unknown classification", (d) => void (firstSurface(d).classification = "not_a_class")],
  ["missing classification", (d) => void delete firstSurface(d).classification],
  ["missing name", (d) => void delete firstSurface(d).name],
  ["empty name", (d) => void (firstSurface(d).name = "")],
  ["empty approvedStorage array", (d) => void (firstSurface(d).approvedStorage = [])],
  ["empty forbiddenStorage array", (d) => void (firstSurface(d).forbiddenStorage = [])],
  [
    "reference application without name",
    (d) => void delete ((systemOfRecord(d).referenceApplications as Json[])[0] as Json).name,
  ],
  ["architecture not an object", (d) => void ((d.plan as Json).architecture = [])],
];

describe("architecture Zod schemas mirror the JSON schema", () => {
  for (const schemaFile of schemaFiles) {
    test(`classification values match ${schemaFile}`, () => {
      expect([...STATE_CLASSIFICATIONS]).toEqual(defsOf(schemaFile).StateClassification?.enum);
    });

    for (const [defName, zodSchema] of zodMirrors) {
      test(`${defName} properties and required fields match ${schemaFile}`, () => {
        const jsonDef = defsOf(schemaFile)[defName];
        expect(jsonDef).toBeDefined();
        expect(shapeOf(z.toJSONSchema(zodSchema) as Json)).toEqual(shapeOf(jsonDef as Json));
      });
    }
  }
});

describe("architecture Zod schemas accept and reject documents like the JSON schema", () => {
  test("accepts the system-of-record example", () => {
    expect(XBriefDocumentSchema.safeParse(example()).success).toBe(true);
  });

  for (const [label, mutate] of invalidMutations) {
    test(`rejects ${label}`, () => {
      const doc = example();
      mutate(doc);
      expect(XBriefDocumentSchema.safeParse(doc).success).toBe(false);
    });
  }

  test("accepts unknown keys inside the architecture block", () => {
    const doc = example();
    firstSurface(doc).customKey = "kept";
    systemOfRecord(doc).customRecord = { x: 1 };
    ((doc.plan as Json).architecture as Json).futureRecord = { x: 1 };
    expect(XBriefDocumentSchema.safeParse(doc).success).toBe(true);
  });
});
