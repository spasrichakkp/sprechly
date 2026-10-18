/* Feature modules hold groups of a controller's methods; this puts them on its class.
   Like class methods they are non-enumerable, and `this` is the controller instance. */
export function installMethods(target, ...groups) {
  for (const group of groups) {
    const descriptors = Object.getOwnPropertyDescriptors(group);
    for (const [name, descriptor] of Object.entries(descriptors)) {
      if (Object.hasOwn(target.prototype, name)) throw new Error(`${target.name}.${name} is defined twice`);
      descriptor.enumerable = false;
    }
    Object.defineProperties(target.prototype, descriptors);
  }
}
