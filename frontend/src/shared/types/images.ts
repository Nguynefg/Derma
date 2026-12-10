export type ModelState = {
  status: string;
  message: string;
  image_type?: string;
  label_count?: number;
  version?: string | null;
  classification_unit?: 'disease' | 'group';
  data_limitations?: string[];
};
