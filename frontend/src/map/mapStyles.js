// Custom Google Maps Styles: Light & Dark Swiggy-inspired themes
export const lightMapStyle = [
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
  { featureType: 'poi.park', stylers: [{ visibility: 'simplified' }, { color: '#e5f3e5' }] },
  { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#ffffff' }] },
  { featureType: 'road.arterial', elementType: 'geometry', stylers: [{ color: '#fff1eb' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#ffe2d4' }] },
  { featureType: 'road.highway', elementType: 'labels.icon', stylers: [{ visibility: 'off' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#d8eefc' }] },
  { featureType: 'landscape.man_made', elementType: 'geometry', stylers: [{ color: '#f7f7f9' }] },
  { featureType: 'landscape.natural', elementType: 'geometry', stylers: [{ color: '#f2f2f5' }] },
  { featureType: 'administrative.land_parcel', stylers: [{ visibility: 'off' }] },
];

export const darkMapStyle = [
  { elementType: 'geometry', stylers: [{ color: '#181920' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#181920' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#8f92a1' }] },
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
  { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#272935' }] },
  { featureType: 'road.arterial', elementType: 'geometry', stylers: [{ color: '#33261f' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#4a2618' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#0f172a' }] },
  { featureType: 'landscape', elementType: 'geometry', stylers: [{ color: '#1e202c' }] },
];
