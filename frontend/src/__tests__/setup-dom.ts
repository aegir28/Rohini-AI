// Testing Library waits 1 s by default for an element to appear. The mock API simulates network latency, so on a
// slower CI runner a findBy… can need longer than that; give every async query the same 5 s headroom.
import { configure } from "@testing-library/dom";

configure({ asyncUtilTimeout: 5_000 });
